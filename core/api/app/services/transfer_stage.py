"""Short-lived, per-editor staging. Never expose Redis keys or private payloads in logs."""

import asyncio
import json
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from typing import Any

from fastapi import HTTPException
from redis.asyncio import Redis
from redis.exceptions import RedisError, WatchError

from app.config import get_settings
from app.security import auth

PROOF_TTL = 15 * 60
STAGE_TTL = 30 * 60
MAX_ATTEMPTS = 5
MAX_REQUESTS = 240
MAX_SCAN_SECONDS = 300
META = "state"
STAGE_PREFIX = "mdhaps:transfer:v1:"
State = dict[str, Any]


def client() -> Any:
    return auth._get_redis_client(get_settings().redis_url)


def storage_client() -> Any:
    # Keep large transfers off the authentication pool. Sending a full batch
    # (up to 32 MiB of rasters plus the export) can exceed its two-second timeout.
    return Redis.from_url(
        get_settings().redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=30
    )


@contextmanager
def guard() -> Iterator[None]:
    try:
        yield
    except WatchError as exc:
        raise HTTPException(409, "transfer_busy") from exc
    except (RedisError, OSError, TimeoutError) as exc:
        # Lack of an ownership record is never permission to access the network.
        raise HTTPException(503, "transfer_busy") from exc


def stage_key(owner: str) -> str:
    return STAGE_PREFIX + "user:" + owner


def seconds(stage: State) -> int:
    return max(0, int(stage["expires"] - time.time()))


def check(raw: str | bytes | None, identifier: str) -> State:
    if raw:
        state: State = json.loads(raw)
        if state["id"] == identifier and seconds(state):
            return state
    raise HTTPException(404, "stage_missing")


async def read(owner: str, identifier: str) -> State:
    with guard():
        raw = await client().hget(stage_key(owner), META)
    return check(raw, identifier)


async def quota(scope: str, count: int, window: int) -> None:
    # Expire even the first increment atomically. Never store a host or user-supplied URL here.
    with guard():
        async with client().pipeline(transaction=True) as pipe:
            key = STAGE_PREFIX + "quota:" + scope
            pipe.incr(key)
            pipe.expire(key, window, nx=True)
            result = await pipe.execute()
    if result[0] > count:
        raise HTTPException(429, "transfer_limit")


async def start(owner: str, **data: Any) -> State:
    await quota("start:" + owner, 12, 900)
    ttl = PROOF_TTL if "site" in data else STAGE_TTL
    state: State = dict(
        id=secrets.token_hex(16),
        expires=int(time.time()) + ttl,
        requests=0,
        revision=0,
        attempts=0,
        images={},
        size=0,
        **data,
    )
    # One active workspace per account. A concurrent old worker cannot restore its
    # record after cancellation or overwrite a newer attempt.
    key = stage_key(owner)
    with guard():
        async with client().pipeline(transaction=True) as pipe:
            pipe.delete(key)
            pipe.hset(key, META, json.dumps(state))
            pipe.expireat(key, state["expires"])
            await pipe.execute()
    return state


async def update(
    owner: str, previous: State, *, fields: dict[str, str] | None = None, **changes: Any
) -> State:
    key = stage_key(owner)
    revised = {**previous, **changes, "revision": previous["revision"] + 1}
    with guard():
        async with (
            storage_client() if fields else nullcontext(client()) as connection,
            connection.pipeline(transaction=True) as pipe,
        ):
            await pipe.watch(key)
            current = check(await pipe.hget(key, META), previous["id"])
            if current["revision"] != previous["revision"]:
                raise HTTPException(409, "transfer_busy")
            pipe.multi()
            pipe.hset(key, mapping={META: json.dumps(revised), **(fields or {})})
            pipe.expireat(key, revised["expires"])
            await pipe.execute()
    return revised


async def private(owner: str, identifier: str, field: str) -> str:
    with guard():
        async with storage_client() as connection:
            raw, value = await connection.hmget(stage_key(owner), [META, field])
    state = check(raw, identifier)
    if state["state"] != "ready" or not value:
        raise HTTPException(404, "stage_missing")
    return value.decode() if isinstance(value, bytes) else str(value)


async def cancel(owner: str, identifier: str) -> State | None:
    key = stage_key(owner)
    with guard():
        async with client().pipeline(transaction=True) as pipe:
            await pipe.watch(key)
            raw = await pipe.hget(key, META)
            if not raw:
                return None
            state: State = json.loads(raw)
            if state["id"] != identifier:
                return None
            pipe.multi()
            pipe.delete(key)
            await pipe.execute()
    return state


def require_owner_permissions(actor: auth.TokenData, state: State) -> None:
    if state.get("site") and not actor.can("settings:manage"):
        raise HTTPException(403, "forbidden")


class RequestBudget:
    """Run the synchronous HTTPS client off-loop, with a shared host cooldown across workers."""

    def __init__(self, owner: str, state: State, host_key: str):
        self.owner = owner
        self.state = state
        self.host_key = host_key
        self.loop = asyncio.get_running_loop()
        self.deadline = time.monotonic() + MAX_SCAN_SECONDS

    async def _ticket(self) -> None:
        key = STAGE_PREFIX + "host:" + self.host_key
        # Do not queue indefinitely behind other importers. This includes attempts
        # to read proof records, metadata and robots.txt, not just the exported posts.
        for _ in range(6):
            current = await read(self.owner, self.state["id"])
            if current["revision"] != self.state["revision"]:
                raise HTTPException(409, "invalid_stage")
            if current["requests"] >= MAX_REQUESTS or time.monotonic() >= self.deadline:
                raise HTTPException(429, "transfer_limit")
            with guard():
                if await client().set(key, "1", nx=True, ex=1):
                    self.state = await update(self.owner, current, requests=current["requests"] + 1)
                    return
            await asyncio.sleep(0.25)
        raise HTTPException(429, "transfer_busy")

    def before_request(self) -> None:
        """Called only on the network worker thread."""
        pending = asyncio.run_coroutine_threadsafe(self._ticket(), self.loop)
        try:
            pending.result(timeout=8)
        except TimeoutError as exc:
            pending.cancel()
            raise HTTPException(503, "transfer_busy") from exc
