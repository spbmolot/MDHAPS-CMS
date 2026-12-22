"""Server-side admin sessions. The browser only receives a random handle."""

import secrets

from fastapi import Depends, HTTPException, Request, Response
from redis.exceptions import RedisError

from app.config import Settings, get_settings
from app.security import auth

SESSION_HEADER = "X-MDHAPS-Session"


def check_browser_request(request: Request, settings: Settings = Depends(get_settings)) -> None:
    _check_request(request, settings, appearance=False)


def check_appearance_request(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Used only by the appearance endpoints, never by the admin session API."""
    _check_request(request, settings, appearance=True)


def _check_request(request: Request, settings: Settings, *, appearance: bool) -> None:
    """Require the non-simple header and an exact trusted origin for browser writes.

    Same-origin GET/HEAD requests can legitimately omit Origin. Never mix the two
    authentication channels or attach browser credentials to a public request.
    """
    origin = request.headers.get("origin")
    own_origin = f"{request.url.scheme if settings.is_development else 'https'}://{request.url.netloc}"
    trusted = set(settings.admin_origins)
    if not trusted:
        trusted.add(own_origin)
        if settings.is_development:
            trusted.update((
                "http://localhost:3011", "http://127.0.0.1:3011"
            ))
    if appearance:
        trusted.update(settings.appearance_origins)
        if settings.is_development and not settings.appearance_origins:
            trusted.update(
                f"http://{host}:{port}"
                for host in ("localhost", "127.0.0.1")
                for port in (3010, 3012)
            )
    if (
        request.headers.getlist(SESSION_HEADER) != ["1"]
        or "authorization" in request.headers or "x-api-key" in request.headers
        or len(request.headers.getlist("origin")) > 1
        or (origin is None and (request.method not in ("GET", "HEAD") or own_origin not in trusted))
        or (origin is not None and origin not in trusted)
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        raise HTTPException(status_code=403, detail="Untrusted browser session request")


def reject_browser_request(request: Request) -> None:
    """In particular, a cookie must never authorize a response containing JWTs."""
    if SESSION_HEADER in request.headers:
        raise HTTPException(status_code=403, detail="Use the browser session endpoint")


def _cookie_name(settings: Settings) -> str:
    return "mdhaps-session" if settings.is_development else "__Host-mdhaps-session"


def _key(handle: str) -> str:
    return f"admin_session:{auth._token_hash(handle)}"


async def check_store(settings: Settings) -> None:
    """Exercise both writes and revocation reads, even on an otherwise healthy replica."""
    client = auth._get_redis_client(settings.redis_url)
    key = f"admin_session_probe:{secrets.token_hex(16)}"
    async with client.pipeline(transaction=False) as pipe:
        pipe.set(key, "1", ex=10)
        pipe.mget(key)
        pipe.getdel(key)
        _, values, removed = await pipe.execute()
    if values != ["1"] or removed != "1":
        raise RedisError("Session store unavailable")


async def browser_tokens(request: Request, settings: Settings) -> auth.TokenPair:
    handle = request.cookies.get(_cookie_name(settings))
    if handle:
        stored = await auth._get_redis_client(settings.redis_url).get(_key(handle))
        if stored:
            return auth.TokenPair.model_validate_json(stored)
    raise HTTPException(status_code=401, detail="Browser session expired")


async def end_browser_session(request: Request, settings: Settings) -> bool:
    """Remove the handle atomically. Expired access must not block revoking refresh."""
    handle = request.cookies.get(_cookie_name(settings))
    if not handle:
        return False
    client = auth._get_redis_client(settings.redis_url)
    stored = await client.getdel(_key(handle))
    if not stored:
        return False
    pair = auth.TokenPair.model_validate_json(stored)
    for token in (pair.access_token, pair.refresh_token):
        try:
            payload = auth.decode_token(token, settings)
        except HTTPException:
            continue
        await auth.revoke_token(token, payload, settings)
    return True


def clear_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        _cookie_name(settings), path="/", secure=not settings.is_development,
        httponly=True, samesite="strict",
    )


async def save_browser_session(
    request: Request, response: Response, pair: auth.TokenPair, settings: Settings, *, rotate: bool
) -> None:
    # A stale refresh must not re-create a session after a competing logout.
    removed = await end_browser_session(request, settings)
    if rotate and not removed:
        raise HTTPException(status_code=401, detail="Browser session expired")
    handle = secrets.token_urlsafe(32)
    ttl = settings.jwt_refresh_token_expire_days * 86400
    await auth._get_redis_client(settings.redis_url).set(_key(handle), pair.model_dump_json(), ex=ttl)
    response.set_cookie(
        _cookie_name(settings), handle, max_age=ttl, path="/", secure=not settings.is_development,
        httponly=True, samesite="strict",
    )
