"""Concurrent editor workload on a disposable large_catalog.py PostgreSQL lab.

Use a dedicated development API with one worker, an isolated Redis and no
outbound integrations. Set MDHAPS_SCALE_DATABASE_URL to the same disposable
mdhaps_scale_* database used by the API. After seeding, open the SEO report
and wait until the first scan completes. From the repository root run

    python tests/load/editor_scale.py --origin http://127.0.0.1:8049 --editors 32 --rounds 3

For a trusted admin origin different from the API, pass --admin-origin
http://127.0.0.1:3011. Use --size if the fixture has fewer than 100000 posts.
The script rotates only its synthetic editor login credentials, edits separate
unscheduled drafts and leaves the changes in the lab. It never publishes.

All browser sessions sign in first. Each round opens the drafts, synchronizes
the saves, then mixes four reads per editor (reports, calendar, translation
matrix and content list). The JSON workload totals exclude sign-in, waiting
for the incremental report and verifying the new broken link in every draft.
Each verify measurement covers the draft read and its filtered SEO report.
"""

import argparse
import asyncio
import json
import os
import re
import secrets
from collections import Counter, defaultdict
from contextlib import AsyncExitStack
from datetime import UTC, datetime, timedelta
from time import perf_counter
from urllib.parse import urlsplit

import asyncpg
import bcrypt
import httpx
from large_catalog import TEXT, uid
from workload import Metrics, local_origin, measure, require

LANGUAGES = tuple(TEXT)
AUDIT = "/api/site-audit"
SESSION = "/api/auth/session"
PERMISSIONS = {"content:read", "content:write", "versions:read", "translations:read"}
MARKER = re.compile(r'<a href="/en/blog/scale-check-[0-9-]+">scale</a>$')


def lab_url(raw):
    parts = urlsplit(raw)
    if (
        parts.scheme not in {"postgresql+asyncpg", "postgresql"}
        or parts.hostname not in {"127.0.0.1", "::1"}
        or not re.fullmatch("/mdhaps_scale_[a-zA-Z0-9_]+", parts.path)
        or parts.query
        or parts.fragment
    ):
        raise ValueError(
            "Expected a disposable local mdhaps_scale_* PostgreSQL database"
        )
    return raw.replace("postgresql+asyncpg:", "postgresql:", 1)


def draft(i):
    return f"garden-{i * 20 + 10:05d}"


def marker(i, version):
    return f"/en/blog/scale-check-{i}-{version}"


async def prepare(db, size, editors):
    """Refuse unrelated data or users. One session lock prevents overlapping runs."""
    if not await db.fetchval(
        "SELECT current_database() LIKE 'mdhaps\\_scale\\_%' "
        "AND pg_try_advisory_lock(hashtext(current_database()), 17031)"
    ):
        raise ValueError("Unexpected database or another editor benchmark in progress")
    if await db.fetchval(
        "SELECT EXISTS(SELECT FROM webhooks WHERE is_active) OR EXISTS(SELECT FROM plugins)"
    ):
        raise ValueError("Use a clean lab without webhooks or plugins")
    if await db.fetchval("SELECT count(*) FROM content WHERE content_type_id='post'") != size:
        raise ValueError("Lab size differs from --size")
    languages = await db.fetch("SELECT code FROM locales WHERE is_active")
    if {row["code"] for row in languages} != set(TEXT):
        raise ValueError("Need all ten large_catalog.py languages")
    slugs = [draft(i) for i in range(editors)]
    rows = await db.fetch(
        """SELECT slug,id FROM content WHERE slug=ANY($1::text[]) AND content_type_id='post'
        AND status='draft' AND publish_at IS NULL AND unpublish_at IS NULL""",
        slugs,
    )
    if dict(rows) != {slug: uid(slug) for slug in slugs}:
        raise ValueError("Missing synthetic drafts or unexpected owner dataset")
    role = await db.fetchrow("SELECT id,permissions FROM roles WHERE name='editor'")
    if not role or not PERMISSIONS <= set(json.loads(role["permissions"])):
        raise ValueError("Need the default editor role")
    workers = asyncio.Semaphore(4)

    async def account(i):
        name = f"scale_editor_{i:03d}"
        password = secrets.token_urlsafe(24)
        async with workers:
            digest = await asyncio.to_thread(
                bcrypt.hashpw, password.encode(), bcrypt.gensalt()
            )
        return uid(name), name, name + "@example.com", password, digest.decode()

    accounts = await asyncio.gather(*(account(i) for i in range(editors)))
    async with db.transaction():
        for key, name, email, _, digest in accounts:
            saved = await db.fetchval(
                """INSERT INTO users(id,username,email,password_hash,role_id,is_active,email_verified)
                VALUES ($1,$2,$3,$4,$5,true,true)
                ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash
                WHERE users.email=excluded.email AND users.username=excluded.username
                AND users.role_id=excluded.role_id AND users.is_active RETURNING id""",
                key,
                name,
                email,
                digest,
                role["id"],
            )
            if saved != key:
                raise ValueError("Refusing to reuse a non-lab account")
    return [(key, email, password) for key, _, email, password, _ in accounts]


async def request(client, path, method="GET", **kwargs):
    response = await client.request(method, path, **kwargs)
    if response.status_code == 401:
        (await client.post(SESSION + "/refresh")).raise_for_status()
        response = await client.request(method, path, **kwargs)
    return response.raise_for_status().json()


async def login(client, account):
    key, email, password = account
    result = await client.post(
        SESSION + "/login", json={"email": email, "password": password}
    )
    user = result.raise_for_status().json()["user"]
    require(user["id"] == key and user["role"] == "editor")
    require(PERMISSIONS <= set(user["permissions"]))


def validate_draft(row, i):
    slug = draft(i)
    require(row["slug"] == slug and row["id"] == uid(slug))
    require(
        row["status"] == "draft" and not row["publish_at"] and not row["unpublish_at"]
    )


async def report(client, size, **params):
    row = await request(
        client, AUDIT, params={"background": True, "group": "links", **params}
    )
    status = row["audit_status"]
    if status["state"] == "running" and "checked" not in row:
        raise ValueError("Warm the audit before starting the benchmark")
    require(status["state"] in {"ready", "running"})
    require(row["checked"] == size and set(row["languages"]) == set(TEXT))
    require(isinstance(row["issues"], list) and row["total"] >= len(row["issues"]))
    return row


async def exercise(clients, size, rounds, timeout):
    """A wave of simultaneous saves per round, then mixed closed-loop reads."""
    everyone = range(len(clients))
    window = datetime.now(UTC).date()
    initial = (await report(clients[0], size))["audit_status"]
    if initial["state"] != "ready":
        raise ValueError("Warm the audit before starting the benchmark")
    metrics = defaultdict(Metrics)
    versions = {}
    states = Counter()
    peak = Counter()
    active = Counter()

    async def timed(name, fn, *args):
        active[name] += 1
        peak[name] = max(active[name], peak[name])
        try:
            return await measure(
                metrics[name], perf_counter(), lambda: fn(*args), timeout
            )
        finally:
            active[name] -= 1

    async def read(i):
        row = await request(clients[i], "/api/content/post/" + draft(i))
        validate_draft(row, i)
        if i in versions:
            require(row["version"] == versions[i])
            require(marker(i, versions[i]) in row["fields"]["body"])
        return row

    async def save(i, row):
        current = row["version"]
        next_version = current + 1
        # Replace just our own marker on repeated runs. Checking this exact URL
        # distinguishes fresh SEO analysis from a cached list or title update.
        body = MARKER.sub("", row["fields"]["body"])
        body += f'<a href="{marker(i, next_version)}">scale</a>'
        updated = await request(
            clients[i],
            "/api/content/post/" + draft(i),
            "PUT",
            json={"expected_version": current, "fields": {"body": body}},
        )
        validate_draft(updated, i)
        require(
            updated["version"] == next_version and updated["fields"]["body"] == body
        )
        versions[i] = next_version

    async def translations(i, turn):
        code = LANGUAGES[(i + turn) % len(LANGUAGES)]
        page = 1 + (i * 17 + turn) % max(1, size // 50)
        data = await request(
            clients[i], "/api/i18n/center", params={"locale": code, "page": page}
        )
        require(data["total"] == size and data["page"] == page and data["items"])
        require(all(code in row["translations"] for row in data["items"]))

    async def calendar(i, turn):
        data = await request(
            clients[i],
            "/api/calendar",
            params={
                "start": f"{window}T00:00:00Z",
                "end": f"{window + timedelta(days=35)}T00:00:00Z",
                "page": 1 + (i + turn) % max(1, min(8, size // 1600)),
            },
        )
        require(data["items"] and "more" in data)

    async def listing(i, turn):
        page = 1 + (i * 173 + turn) % (size // 10)
        data = await request(
            clients[i], "/api/editor-content/post", params={"page": page}
        )
        require(data["total"] == size and data["page"] == page and data["items"])

    async def audit(i, turn):
        row = await report(clients[i], size)
        states[row["audit_status"]["state"]] += 1

    async def mixed(i, turn):
        ops = [audit, calendar, translations, listing]
        for index in range(len(ops)):
            op = ops[(i + turn + index) % len(ops)]
            await timed(op.__name__, op, i, turn)

    start = perf_counter()
    for turn in range(rounds):
        # gather is the barrier. No editor enters the next wave until every
        # editor has finished this one, including failed or timed-out reads.
        rows = await asyncio.gather(*(timed("open", read, i) for i in everyone))
        valid = [i for i in everyone if rows[i] is not None]
        metrics["save"].missed += len(clients) - len(valid)
        await asyncio.gather(*(timed("save", save, i, rows[i]) for i in valid))
        await asyncio.gather(*(mixed(i, turn) for i in everyone))
    elapsed = perf_counter() - start
    total = Metrics()
    for group in metrics.values():
        total.merge(group)

    async def check(i):
        await read(i)
        row = await report(clients[i], 1, q=draft(i))
        details = [
            r["detail"]
            for r in row["issues"]
            if r["id"] == uid(draft(i))
            and r["detail"].startswith("/en/blog/scale-check-")
        ]
        require(details == [marker(i, versions[i])])

    async def settled():
        while True:
            status = (await report(clients[0], size))["audit_status"]
            if (
                status["state"] == "ready"
                and status["generation"] != initial["generation"]
            ):
                require(status["mode"] == "incremental")
                return status
            await asyncio.sleep(1)

    pending = perf_counter()
    final = await measure(metrics["settle"], pending, settled, timeout)
    if final:
        await asyncio.gather(*(timed("verify", check, i) for i in versions))
    return {
        "editors": len(clients),
        "rounds": rounds,
        "posts": size,
        "locales": len(TEXT),
        "seconds": round(elapsed, 3),
        "rps": round(total.latencies.total() / elapsed, 2),
        "workload": total.report(),
        "peak_in_flight": dict(peak),
        "operations": {key: group.report() for key, group in metrics.items()},
        "audit_states": dict(states),
        "initial": initial,
        "final": final,
        "ok": not any(m.failures or m.missed for m in metrics.values())
        and len(versions) == len(clients)
        and bool(final),
    }


async def run(args):
    origin = local_origin(args.origin)
    admin = local_origin(args.admin_origin or origin)
    if not (
        1 <= args.editors <= 100
        and 1 <= args.rounds <= 1000
        and 100 <= args.size <= 100000
        and args.size >= args.editors * 20
        and 1 <= args.timeout <= 1800
    ):
        raise ValueError("Invalid number of editors, rounds, posts or timeout")
    async with AsyncExitStack() as stack:
        db = await asyncpg.connect(lab_url(os.environ["MDHAPS_SCALE_DATABASE_URL"]))
        stack.push_async_callback(db.close)
        accounts = await prepare(db, args.size, args.editors)
        clients = [
            await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url=origin,
                    headers={"Origin": admin, "X-MDHAPS-Session": "1"},
                    timeout=args.timeout,
                    trust_env=False,
                )
            )
            for _ in accounts
        ]
        try:
            for client, account in zip(clients, accounts, strict=True):
                await login(client, account)
            return await exercise(clients, args.size, args.rounds, args.timeout)
        finally:
            await asyncio.gather(
                *(
                    client.post(SESSION + "/logout")
                    for client in clients
                    if client.cookies
                ),
                return_exceptions=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--admin-origin")
    parser.add_argument("--editors", type=int, default=32)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--size", type=int, default=100000)
    parser.add_argument("--timeout", type=int, default=180)
    result = asyncio.run(run(parser.parse_args()))
    print(json.dumps(result), flush=True)
    raise SystemExit(0 if result["ok"] else 1)
