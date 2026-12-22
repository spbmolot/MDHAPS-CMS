"""Repeatable read workload against a local large_catalog.py lab, before or after."""
import argparse
import asyncio
import json
import math
import os
import statistics
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import httpx

from large_catalog import TEXT


def summary(times):
    return {
        "n": len(times),
        "median_ms": round(statistics.median(times), 1),
        "p95_ms": round(sorted(times)[math.ceil(0.95 * len(times)) - 1], 1),
        "max_ms": round(max(times), 1),
    }


async def check_search(public):
    """Probe the published generation with no editor credentials."""
    timings = []
    for code, (_, title, _) in TEXT.items():
        started = time.perf_counter()
        response = await public.get(
            "search", params={"q": title, "content_type": "post", "locale": code, "limit": 10}
        )
        timings.append((time.perf_counter() - started) * 1000)
        hits = response.raise_for_status().json()["hits"]
        if not hits or any(
            hit["status"] != "published"
            or not hit["title"].startswith(title)
            or int(hit["slug"].removeprefix("garden-")) % 10 == 0
            for hit in hits
        ):
            raise RuntimeError(f"Missing or incorrect public search results for {code}")
    print(json.dumps({"search": summary(timings)}))


async def measure(origin, legacy, search_only=False):
    parsed = urlsplit(origin)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "::1"}
        or parsed.path
        or parsed.query
        or parsed.fragment
        or parsed.username
    ):
        raise ValueError("Use a loopback API origin without a path")
    async with (
        httpx.AsyncClient(
            base_url=origin + "/api/", timeout=180, trust_env=False
        ) as editor,
        httpx.AsyncClient(
            base_url=origin + "/api/", timeout=180, trust_env=False
        ) as public,
    ):
        if search_only:
            await check_search(public)
            return
        auth = await editor.post(
            "auth/login",
            json={
                "email": os.environ["E2E_ADMIN_EMAIL"],
                "password": os.environ["E2E_ADMIN_PASSWORD"],
            },
        )
        editor.headers["Authorization"] = (
            "Bearer " + auth.raise_for_status().json()["access_token"]
        )
        first = (
            (await public.get("content/post/garden-00001")).raise_for_status().json()
        )
        now = datetime.now(UTC).date()
        days = f"start={now}T00:00:00Z&end={now+timedelta(days=35)}T00:00:00Z"
        cases = {
            "home_panel": "content/post?limit=100"
            if legacy
            else "admin/activity",
            "posts": "content/post?limit=10&page=201"
            if legacy
            else "editor-content/post?limit=10&page=201",
            "translation": "i18n/center",
            "translation_ar": "i18n/center?locale=ar",
            "translation_search": "i18n/center?q=garden-00001",
            "calendar": "calendar?" + days,
            "tag": "content/post?locale=ru&tag=zone-01&limit=10",
            "navigation": "content/post/garden-00002/navigation?locale=ru",
            "audit": "site-audit?group=links",
            "impact": "site-audit/impact/"
            + first["id"]
            + ("" if legacy else "?limit=40"),
        }

        async def request(key, path):
            if key == "navigation" and legacy:
                return [
                    await public.get(
                        f"content/post?page={i}&limit=100&status=published&locale=ru"
                    )
                    for i in range(1, 11)
                ]
            return [
                await (public if key in ("tag", "navigation") else editor).get(path)
            ]

        result = {}
        for key, path in cases.items():
            timings = []
            for _ in range(4 if key in ("audit", "impact") else 8):
                t = time.perf_counter()
                responses = await request(key, path)
                timings.append((time.perf_counter() - t) * 1000)
                for resp in responses:
                    resp.raise_for_status()
                data = responses[0].json()
                if key == "navigation" and not legacy:
                    assert data["older"]["slug"] == "garden-00001"
                if key in ("posts", "calendar", "tag"):
                    assert data["items"]
            result[key] = {
                "first_ms": round(timings[0], 1),
                **summary(timings[1:]),
                "bytes": sum(len(r.content) for r in responses),
                "requests": len(responses),
            }
            print(json.dumps({key: result[key]}), flush=True)

        async def run(user):
            values = []
            for step in range(20):
                code = list(TEXT)[(step + user) % len(TEXT)]
                if user < 4:
                    path = (
                        f"content/post?limit=10&locale={code}&page={step+1}"
                        if step % 2
                        else f"content/post/garden-{step+1:05d}"
                    )
                    client = public
                else:
                    path = (
                        f"i18n/center?locale={code}&page={step+1}"
                        if step % 2
                        else cases["calendar"]
                    )
                    client = editor
                start = time.perf_counter()
                r = await client.get(path)
                values.append((time.perf_counter() - start) * 1000)
                r.raise_for_status()
                assert r.json()
            return values

        started = time.perf_counter()
        groups = await asyncio.gather(*(run(i) for i in range(6)))
        elapsed = time.perf_counter() - started
        print(
            json.dumps(
                {
                    "mixed": {
                        "rps": round(120 / elapsed, 1),
                        "readers": summary(sum(groups[:4], [])),
                        "editors": summary(sum(groups[4:], [])),
                    }
                }
            )
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--origin", required=True)
    cli.add_argument("--legacy", action="store_true")
    cli.add_argument("--search-only", action="store_true", help="Check all ten indexed languages")
    args = cli.parse_args()
    asyncio.run(measure(args.origin, args.legacy, args.search_only))
