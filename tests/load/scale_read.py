"""Isolate anonymous rendering after the trials using real, published translations."""
from time import perf_counter

import httpx

from large_catalog import TEXT
from scale_stack import API, SITE
from workload import require


def articles():
    # The timed reader exercises fallback as well. Here avoid both missing
    # translations and drafts, and use URLs outside that reader's sequence.
    for j, (code, (_, title, _)) in enumerate(TEXT.items()):
        start = 3700 + 9010 * j
        number = next(
            i
            for i in range(start, start + 10)
            if i % 10 > 1 and (i + 3 * j) % 5 and (i + j) % 13
        )
        yield code, f"garden-{number:05d}", f"{title} · {number:05d}"


async def check_public():
    """One sequential sample per language. No latency threshold or aggregate p95."""
    rows = []
    async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
        for code, slug, title in articles():
            elapsed = {}

            async def get(name, url):
                start = perf_counter()
                response = await client.get(url)
                elapsed[name] = round((perf_counter() - start) * 1000, 2)
                return response.raise_for_status()

            page = await get("html", f"{SITE}/{code}/blog/{slug}")
            require(f'lang="{code}"' in page.text and "</article>" in page.text)
            require(f'"headline":"{title}"' in page.text)
            post = await get("post", f"{API}/api/content/post/{slug}")
            require(post.json()["slug"] == slug)
            translation = await get(
                "translation", f"{API}/api/i18n/content/post/{slug}/translations/{code}"
            )
            require(translation.json()["fields"]["title"] == title)
            nav = await get(
                "navigation", f"{API}/api/content/post/{slug}/navigation?locale={code}"
            )
            cards = nav.json()
            require(len(cards["related"]) == 3)
            for key in ("older", "newer"):
                require(cards[key]["slug"] in page.text)
            rows.append(dict(locale=code, slug=slug, timings_ms=elapsed))
    return rows
