"""Deterministic faults against the disposable processes and containers created by lab.py."""
import asyncio
import secrets
from statistics import median
from time import monotonic

from aiohttp import web

from lab import LEASE, docker, stop


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def elapsed(start):
    return round((monotonic() - start) * 1000)


async def search(lab, post):
    result = await lab.public.get(
        "/api/search",
        params={
            "q": post["fields"]["title"],
            "content_type": "post",
            "locale": "en",
        },
    )
    hits = result.raise_for_status().json()["hits"]
    return any(
        hit["id"] == post["id"] and hit["title"] == post["fields"]["title"]
        for hit in hits
    )


async def indexed(lab, post, timeout=45):
    start = monotonic()
    while True:
        response = await lab.raw.get("/indexes/post_en/documents/" + post["id"])
        if response.status_code == 200:
            doc = response.json()
            if (
                doc["source_version"] == post["version"]
                and doc["title"] == post["fields"]["title"]
            ):
                return
        if monotonic() - start > timeout:
            raise TimeoutError("Expected version missing in the physical index")
        await asyncio.sleep(0.15)


async def update(lab, post):
    result = await lab.admin.put(
        "/api/content/post/" + post["slug"],
        json={
            "expected_version": post["version"],
            "fields": {"title": "version" + secrets.token_hex(6), "body": "Fixture"},
        },
    )
    return result.raise_for_status().json()


async def verify(lab, post):
    await lab.drain()
    await indexed(lab, post)
    require(await search(lab, post), "Search is missing the latest version")
    article = await lab.public.get("/api/content/post/" + post["slug"])
    require(
        article.raise_for_status().json()["version"] == post["version"], "API stale"
    )
    page = await lab.public.get(lab.site + "/blog/" + post["slug"])
    require(post["fields"]["title"] in page.raise_for_status().text, "Theme stale")


class HoldWrite:
    """Capture the worker *after* admission to its outgoing HTTP request."""

    def __init__(self, staging):
        self.staging = staging
        self.worker = asyncio.get_running_loop().create_future()
        self.release = asyncio.Event()

    async def __call__(self, worker, request, body):
        if self.worker.done() or request.method not in ("POST", "PUT"):
            return
        name = "/indexes/mdhaps-stage-" if self.staging else "/indexes/post_en/"
        if request.path.startswith(name) and request.path.endswith("/documents"):
            self.worker.set_result(worker)
            await self.release.wait()
            if self.staging:
                # The interrupted upload did not reach Meilisearch.
                raise web.HTTPServiceUnavailable()


async def killed_writer(lab, post):
    return await lease_loss(lab, post, terminate=True)


async def lease_loss(lab, initial, *, terminate=False):
    gate = HoldWrite(False)
    pools = await lab.pools()
    lab.intercept = gate
    suspended = None
    try:
        old = await update(lab, initial)
        i = await asyncio.wait_for(gate.worker, 45)
        worker = next(
            p for p in lab.handles[i] if p.pid == pools[lab.active.index(i)]["pid"]
        )
        lab.active.remove(i)
        if terminate:
            stop(lab.processes[i])
        else:
            worker.suspend()
            suspended = worker
        start = monotonic()
        latest = await update(lab, old)
        await indexed(lab, latest)
        # No original delivery is left to repair a stale document. The delayed
        # reconciliation must still have a durable row even if this process died.
        async with asyncio.timeout(30):
            while await lab.db.fetchval(
                "SELECT count(*) FROM sync_jobs WHERE channel = 'search' "
                "AND (lease_id IS NOT NULL OR due_at <= now())"
            ):
                await asyncio.sleep(0.05)
        pending = await lab.db.fetchval(
            "SELECT count(*) FROM sync_jobs WHERE channel = 'search' AND lease_id IS NULL "
            "AND payload->>'_settlement' = 'true'"
        )
        require(pending, "Takeover lost the deferred reconciliation")
        require(await search(lab, latest), "No takeover by second worker")
        takeover = elapsed(start)
        # Reproduce the race even if the original SDK call has already timed out.
        gate.release.set()
        await indexed(lab, old, timeout=LEASE)
        stale = monotonic()
        require(
            not await search(lab, old),
            "Old physical document leaked through public search",
        )
    finally:
        gate.release.set()
        lab.intercept = None
        if suspended:
            suspended.resume()
            lab.active.append(i)
    await indexed(lab, latest)
    repaired = elapsed(stale)
    await verify(lab, latest)
    verified = elapsed(stale)
    if terminate:
        await lab.start_worker(i)
    return latest, {
        "lease_seconds": LEASE,
        "terminated": terminate,
        "takeover_ms": takeover,
        "late_write_observed": True,
        "repaired_ms": repaired,
        "verified_ms": verified,
        "final_version": latest["version"],
    }


async def restart_during_rebuild(lab, post):
    gate = HoldWrite(True)
    lab.intercept = gate
    try:
        res = await lab.admin.post("/api/health/operations/reindex")
        require(res.status_code == 202, "Rebuild not queued")
        i = await asyncio.wait_for(gate.worker, 90)
        lab.active.remove(i)
        start = monotonic()
        stop(lab.processes[i])
    finally:
        lab.intercept = None
        gate.release.set()

    checks = 0
    while True:
        require(await search(lab, post), "Active index lost during rebuild")
        checks += 1
        if not await lab.db.fetchval("SELECT count(*) FROM sync_jobs"):
            break
        if elapsed(start) > 150000:
            raise TimeoutError("Rebuild failed to recover")
        await asyncio.sleep(0.4)
    recovery = elapsed(start)
    indexes = (
        (await lab.raw.get("/indexes?limit=1000")).raise_for_status().json()["results"]
    )
    require(
        not any(idx["uid"].startswith("mdhaps-stage-") for idx in indexes),
        "Orphan stage",
    )
    await verify(lab, post)
    await lab.start_worker(i)
    return {
        "recovery_ms": recovery,
        "available_searches": checks,
        "workers_after": len(lab.active),
    }


async def slow_search(lab, post):
    reached = asyncio.Event()
    release = asyncio.Event()
    count = 16
    blocked = [0, 0]

    async def occupancy():
        return [pool["in_use"] for pool in await lab.pools()]

    baseline = await occupancy()

    async def intercept(worker, request, body):
        if request.path.endswith("/search") or request.path == "/multi-search":
            blocked[worker] += 1
            # Small runners can have fewer executor threads than client requests.
            if min(blocked) >= 3:
                reached.set()
            await release.wait()

    lab.intercept = intercept
    start = monotonic()
    tasks = [asyncio.create_task(search(lab, post)) for _ in range(count)]
    try:
        await asyncio.wait_for(reached.wait(), 4)
        samples = []
        for _ in range(3):
            await asyncio.sleep(0.1)
            samples.append(await occupancy())
        occupied = [median(group) for group in zip(*samples, strict=True)]
        stalled = blocked.copy()
        content = monotonic()
        reader = await lab.public.get("/api/content/post/" + post["slug"])
        reader.raise_for_status()
        latency = elapsed(content)
        require(
            all(
                current <= initial + 1
                for current, initial in zip(occupied, baseline, strict=True)
            ),
            "Search retained connections while waiting for Meilisearch",
        )
    finally:
        release.set()
        lab.intercept = None
        results = await asyncio.gather(*tasks, return_exceptions=True)
    require(all(ok is True for ok in results), "Lost requests in delayed search")
    return {
        "in_flight": count,
        "blocked_by_process": stalled,
        "baseline": baseline,
        "samples": samples,
        "in_use": occupied,
        "content_ms": latency,
        "elapsed_ms": elapsed(start),
    }


async def redis_outage(lab, post):
    browser = await lab.client(
        lab.api, headers={"X-MDHAPS-Session": "1", "Origin": lab.api}
    )
    (
        await browser.post("/api/auth/session/login", json=lab.credentials)
    ).raise_for_status()
    (await browser.get("/api/auth/me")).raise_for_status()
    await docker("stop", "--time", "10", lab.redis)
    try:
        results = {
            "editorial": (await lab.public.get("/api/health/editorial")).status_code,
            "session": (await browser.get("/api/auth/me")).status_code,
            "ready": (await lab.public.get("/api/health/ready")).status_code,
            "article": (
                await lab.public.get("/api/content/post/" + post["slug"])
            ).status_code,
        }
    finally:
        start = monotonic()
        await docker("start", lab.redis)
    await lab.ready(lab.api + "/api/health/editorial")
    (await browser.get("/api/auth/me")).raise_for_status()
    require(
        results == {"editorial": 503, "session": 503, "ready": 200, "article": 200},
        f"Unexpected Redis degradation: {results}",
    )
    return {"during": results, "same_session_recovered_ms": elapsed(start)}


async def run_faults(lab):
    slug = "fixture" + secrets.token_hex(8)
    response = await lab.admin.post(
        "/api/content/post",
        json={
            "slug": slug,
            "status": "published",
            "fields": {"title": slug, "body": "Fixture"},
        },
    )
    post = response.raise_for_status().json()
    await verify(lab, post)
    report = {}
    for name, drill in [
        ("slow_search", slow_search),
        ("lease_loss", lease_loss),
        ("killed_writer", killed_writer),
        ("interrupted_rebuild", restart_during_rebuild),
        ("redis", redis_outage),
    ]:
        print("Starting", name, flush=True)
        result = await drill(lab, post)
        if name in {"lease_loss", "killed_writer"}:
            post, result = result
        print(name, result, flush=True)
        report[name] = result
    await verify(lab, post)
    report["ok"] = True
    return report
