"""Measure HTTP responses on loopback, including validation against the database."""
import asyncio
import time
from datetime import timedelta
from unittest.mock import patch

from .metrics import latency, score, summarize
from .site import api, populate, synthetic


async def request(client, path, **params):
    start = time.perf_counter()
    response = await client.get(path, params=params)
    elapsed = (time.perf_counter() - start) * 1000
    return response.raise_for_status().json(), elapsed


async def compare(dataset, repeats, ratio):
    from app.services.search_indexer import reindex

    await populate(
        (doc["slug"], "post", "published", doc["en"], doc["ru"]) for doc in dataset["documents"]
    )
    samples = []
    async with api() as client:
        if await reindex() != len(dataset["documents"]):
            raise RuntimeError("Incomplete search corpus")
        for cycle in range(-1, repeats):
            for index, query in enumerate(dataset["queries"]):
                modes = [("keyword", 0), ("hybrid", ratio)]
                if (cycle + index) % 2:
                    modes.reverse()
                for mode, weight in modes:
                    data, elapsed = await request(
                        client,
                        "search",
                        q=query["q"],
                        locale=query["locale"],
                        content_type="post",
                        semantic_ratio=weight,
                        limit=5,
                    )
                    if cycle < 0:
                        continue
                    hits = [hit["slug"] for hit in data["hits"]]
                    samples.append(
                        {
                            "mode": mode,
                            "locale": query["locale"],
                            "index": index,
                            "ms": round(elapsed, 3),
                            "hits": hits,
                            **score(hits, query["relevant"]),
                        }
                    )
    summary = {
        lang: {
            mode: summarize([r for r in samples if r["mode"] == mode and r["locale"] == lang])
            for mode in ("keyword", "hybrid")
        }
        for lang in ("en", "ru")
    }
    return {
        "source": dataset["source"],
        "model": "multilingual-e5-small",
        "ratio": ratio,
        "documents": len(dataset["documents"]),
        "summary": summary,
        "samples": samples,
    }


async def read_test(client, slug, delay, waves, concurrency):
    from meilisearch.index import Index

    real_search = Index.search

    def delayed(index, *args, **kwargs):
        # Inject only at the blocking client boundary used by the CMS.
        if delay:
            time.sleep(delay / 1000)
        return real_search(index, *args, **kwargs)

    reads = []
    searches = []
    path = "content/post/" + slug
    with patch.object(Index, "search", delayed):
        for wave in range(waves + 1):
            batch = await asyncio.gather(
                request(client, "search", q="CMS", content_type="post", locale="en", limit=5),
                *(request(client, path) for _ in range(concurrency)),
            )
            if not batch[0][0]["hits"] or any(result["slug"] != slug for result, _ in batch[1:]):
                raise RuntimeError("Unexpected response under load")
            if wave:
                searches.append(batch[0][1])
                reads.extend(ms for _, ms in batch[1:])
    if delay and min(searches) < delay:
        raise RuntimeError("Search delay was not exercised")
    return {
        "delay_ms": delay,
        "read": latency(reads),
        "search": latency(searches),
        "read_ms": [round(v, 3) for v in reads],
        "search_ms": [round(v, 3) for v in searches],
    }


async def publication_test(client, tick):
    from sqlalchemy import select

    from app.core.datetimes import utc_now
    from app.db.core_models import Content
    from app.db.session import get_session_context

    async with get_session_context() as db:
        drafts = (
            await db.scalars(
                select(Content).where(Content.status == "draft").order_by(Content.slug).limit(3)
            )
        ).all()
        if not drafts:
            return None
        start = utc_now()
        due = []
        for n, item in enumerate(drafts):
            item.publish_at = start + timedelta(seconds=tick * (n + 1) / (len(drafts) + 1))
            due.append((f"content/{item.content_type_id}/{item.slug}", item.publish_at))
        await db.commit()

    async def visible(path, when):
        await asyncio.sleep(max(0, (when - utc_now()).total_seconds()))
        while True:
            response = await client.get(path)
            if response.status_code == 200:
                return (utc_now() - when).total_seconds() * 1000
            if response.status_code != 404:
                response.raise_for_status()
            if (utc_now() - when).total_seconds() > 2 * tick + 10:
                raise TimeoutError("Publication did not become visible")
            await asyncio.sleep(0.1)

    delays = await asyncio.gather(*(visible(*pair) for pair in due))
    return {**latency(delays), "lag_ms": [round(v, 2) for v in delays]}


async def load(shape, scale, tick, delay, waves, concurrency):
    from app.services.search_indexer import reindex

    rows = [(f"article-{n}", *data) for n, data in enumerate(synthetic(shape, scale))]
    await populate(rows)
    slug = next(s for s, k, status, *_ in rows if k == "post" and status == "published")
    rebuild = []
    async with api() as client:
        for _ in range(3):
            start = time.perf_counter()
            count = await reindex()
            rebuild.append(round((time.perf_counter() - start) * 1000, 2))
            if count != len(rows):
                raise RuntimeError("Incomplete rebuild")
        cases = [await read_test(client, slug, ms, waves, concurrency) for ms in (0, delay)]
        publication = await publication_test(client, tick)
    return {
        "shape": shape,
        "scale": scale,
        "rows": count,
        "readers": concurrency,
        "cases": cases,
        "tick_s": tick,
        "publication": publication,
        "reindex_ms": rebuild,
    }
