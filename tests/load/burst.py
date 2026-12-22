"""Measure first public visibility of scheduled revisions on the isolated load lab."""

import asyncio
import math
import secrets
from collections import Counter
from datetime import UTC, datetime, timedelta
from time import perf_counter

import httpx

CHANNELS = ("api", "site", "search")
DELAY_SECONDS = 0.15
POLL_SECONDS = 0.25
OBSERVE_SECONDS = 120
CONCURRENCY = 6


def title(slug):
    return "Approved " + slug


async def bounded(items, operation):
    limit = asyncio.Semaphore(CONCURRENCY)

    async def run(item):
        async with limit:
            return await operation(item)

    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(run(item)) for item in items]
    return [task.result() for task in tasks]


async def change(admin, slug, revision, action, **properties):
    body = {
        "action": action,
        "base_version": revision["base_version"],
        "expected_id": revision.get("id"),
        "expected_lock": revision.get("lock"),
        **properties,
    }
    result = await admin.post(f"/api/editorial/post/{slug}", json=body)
    return result.raise_for_status().json()


async def prepare(admin, slug):
    draft = await admin.post(
        "/api/content/post",
        json={
            "slug": slug,
            "status": "draft",
            "fields": {"title": "Private " + slug, "body": "<p>Original</p>"},
        },
    )
    rev = {"base_version": draft.raise_for_status().json()["version"]}
    rev = await change(
        admin,
        slug,
        rev,
        "save",
        fields={
            "title": title(slug),
            "body": "<p>Approved release</p>",
        },
    )
    rev = await change(admin, slug, rev, "submit")
    rev = await change(admin, slug, rev, "approve")
    if rev["state"] != "approved":
        raise RuntimeError(f"{slug} was not approved")
    return rev


async def search(lab, marker):
    result = await lab.public.get(
        "/api/search",
        params={
            "q": marker,
            "locale": "en",
            "content_type": "post",
            "limit": 100,
        },
        timeout=10,
    )
    hits = result.raise_for_status().json()["hits"]
    if len(hits) >= 100 or any(
        not hit["slug"].startswith(marker + "-") for hit in hits
    ):
        raise RuntimeError("Ambiguous search page")
    if any(hit["title"] != title(hit["slug"]) for hit in hits):
        raise RuntimeError("Unexpected search title")
    return {hit["slug"] for hit in hits}


async def visible(lab, channel, slug):
    if channel == "api":
        result = await lab.public.get(f"/api/content/post/{slug}", timeout=10)
    else:
        result = await lab.public.get(
            f"{lab.site}/blog/{slug}",
            timeout=10,
            headers={"Cookie": "locale_choice=en"},
        )
    if result.status_code == 404:
        return False
    result.raise_for_status()
    if channel == "api":
        data = result.json()
        valid = data["fields"]["title"] == title(slug) and data["status"] == "published"
    else:
        valid = "<h1" in result.text and title(slug) in result.text
    if result.status_code != 200 or not valid:
        raise RuntimeError(f"Unexpected {channel} response for {slug}")
    return True


async def scan(lab, channel, slugs, observe):
    """Group only unique search markers. Every other probe reads an individual URL."""
    if channel == "search":
        markers = {slug.split("-")[0] for slug in slugs}
        for marker in sorted(markers):
            hits = await search(lab, marker)
            for slug in slugs:
                if slug.startswith(marker + "-"):
                    observe(slug, slug in hits)
    else:

        async def probe(slug):
            observe(slug, await visible(lab, channel, slug))

        await bounded(slugs, probe)


async def check(lab, slugs, expected):
    """One complete scan after draining, independent of the first observation."""
    for channel in CHANNELS:
        wrong = []

        def record(slug, actual):
            if actual != expected:
                wrong.append(slug)

        await scan(lab, channel, slugs, record)
        if wrong:
            raise RuntimeError(
                f"Unexpected {channel} baseline for {len(wrong)} entries, e.g. {wrong[0]}"
            )


def summarize(values):
    samples = sorted(v for v in values if v is not None)
    return {
        "observed": len(samples),
        "max_ms": samples[-1] if samples else None,
        **{
            f"p{p}_ms": samples[math.ceil(len(samples) * p / 100) - 1]
            if samples
            else None
            for p in (50, 95, 99)
        },
    }


async def observe(lab, slugs, expected, due):
    timings = {slug: dict.fromkeys(CHANNELS) for slug in slugs}
    errors = Counter()
    remaining = (due - datetime.now(UTC)).total_seconds()
    if remaining < 0:
        raise RuntimeError(
            "Setup passed the deadline, cannot measure an unbiased burst"
        )
    start = perf_counter() + remaining
    await asyncio.sleep(remaining)

    async def poll(channel):
        pending = dict.fromkeys(slugs)

        def record(slug, actual):
            if actual == expected:
                timings[slug][channel] = math.ceil((perf_counter() - start) * 1000)
                del pending[slug]

        async with asyncio.timeout(OBSERVE_SECONDS):
            while pending:
                try:
                    await scan(lab, channel, list(pending), record)
                except* httpx.HTTPError as exc:
                    errors[channel] += len(exc.exceptions)
                if pending:
                    await asyncio.sleep(POLL_SECONDS)

    async def monitor(channel):
        try:
            await poll(channel)
        except TimeoutError:
            errors[channel + "_timeout"] += 1

    async with asyncio.TaskGroup() as tasks:
        for channel in CHANNELS:
            tasks.create_task(monitor(channel))

    channels = {
        channel: summarize(v[channel] for v in timings.values()) for channel in CHANNELS
    }
    complete = all(summary["observed"] == len(slugs) for summary in channels.values())
    await lab.drain()
    drained_ms = math.ceil((perf_counter() - start) * 1000)
    await check(lab, slugs, expected)
    return {
        "ok": complete and not errors,
        "due_utc": due.isoformat(),
        "drained_by_ms": drained_ms,
        "errors": dict(errors),
        **channels,
        "first_observed_ms": timings,
    }


async def run_burst(lab, count=101):
    """Exercise the public and editorial HTTP contracts without triggering workers directly."""
    if count < 1:
        raise ValueError("count must be positive")
    markers = ["burst" + secrets.token_hex(8) for _ in range(math.ceil(count / 50))]
    slugs = [f"{markers[i // 50]}-{i}" for i in range(count)]
    result = {
        "ok": False,
        "count": count,
        "delay_seconds": DELAY_SECONDS,
        "poll_seconds": POLL_SECONDS,
        "parallel_per_channel": CONCURRENCY,
    }
    original_delay = lab.delay
    try:
        lab.delay = 0
        revisions = await bounded(slugs, lambda slug: prepare(lab.admin, slug))
        approved = dict(zip(slugs, revisions, strict=True))
        await lab.drain()
        due = datetime.now(UTC) + timedelta(seconds=20)

        async def schedule(slug):
            row = await change(
                lab.admin, slug, approved[slug], "schedule", publish_at=due.isoformat()
            )
            if (
                row["state"] != "scheduled"
                or datetime.fromisoformat(row["publish_at"]) != due
            ):
                raise RuntimeError(f"Scheduled time mismatch for {slug}")

        await bounded(slugs, schedule)
        await check(lab, slugs, False)
        lab.delay = DELAY_SECONDS
        result["publish"] = await observe(lab, slugs, True, due)

        lab.delay = 0
        end = datetime.now(UTC) + timedelta(seconds=40)

        async def set_end(slug):
            path = f"/api/content/post/{slug}"
            version = approved[slug]["base_version"] + 1
            result = await lab.admin.put(
                path,
                json={
                    "expected_version": version,
                    "unpublish_at": end.isoformat(),
                },
            )
            row = result.raise_for_status().json()
            if (
                row["version"] != version + 1
                or datetime.fromisoformat(row["unpublish_at"]) != end
            ):
                raise RuntimeError(f"Expiry time mismatch for {slug}")

        await bounded(slugs, set_end)
        # Updating the version hides old search documents until indexing completes.
        await lab.drain()
        await check(lab, slugs, True)
        lab.delay = DELAY_SECONDS
        result["unpublish"] = await observe(lab, slugs, False, end)
        result["ok"] = result["publish"]["ok"] and result["unpublish"]["ok"]
    finally:
        lab.delay = original_delay
    return result
