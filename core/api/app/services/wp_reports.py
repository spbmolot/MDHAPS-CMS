"""Private, bounded reports. No request follows a URL discovered in imported content."""

import csv
import io
from collections import Counter, defaultdict
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from fastapi import Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.wp_jobs import WordPressBatch, WordPressJob, WordPressRecord
from app.db.session import get_session_context
from app.services.migration_article import canonical

FIELDS = ("kind", "wp_id", "source_url", "target_url", "state", "reason", "content_id", "version")
Entry = dict[str, Any]


def path(url: str) -> str:
    parsed = urlsplit(canonical(url))
    return parsed.path + ("?" + parsed.query if parsed.query else "")


def redirect_issues(edges: dict[str, str]) -> dict[str, str]:
    """Classify a functional graph in linear time, without following HTTP redirects."""
    problems: dict[str, str] = {}
    visited: set[str] = set()
    for start in edges:
        sequence: dict[str, int] = {}
        here = start
        while here in edges and here not in visited and here not in sequence:
            sequence[here] = len(sequence)
            here = edges[here]
        loop = sequence.get(here, len(sequence))
        for address, i in sequence.items():
            if not edges[address]:
                problems[address] = "not_found"
            elif i >= loop:
                problems[address] = "cycle"
            elif edges[address] in edges:
                problems[address] = "chain"
        visited.update(sequence)
    return problems


@dataclass
class Routes:
    host: str
    targets: dict[str, str]
    issues: dict[str, str]

    def link(self, url: str) -> tuple[str, str, str]:
        if urlsplit(url).netloc != self.host:
            return "external", "", "external"
        key = path(url)
        target = self.targets.get(key, "")
        if problem := self.issues.get(key):
            return problem, target, problem
        return ("linked", target, "") if target else ("not_found", "", "not_found")


async def routes(session: AsyncSession, job: WordPressJob) -> Routes:
    targets: dict[str, str] = {}
    destinations: Counter[str] = Counter()
    rows = await session.stream(
        select(
            WordPressRecord.source_url,
            WordPressRecord.alias,
            WordPressRecord.target_url,
            WordPressRecord.state,
            WordPressRecord.reason,
            WordPressRecord.baseline,
        )
        .where(WordPressRecord.job_id == job.id)
        .execution_options(yield_per=256)
    )
    async for url, alias, target, state, reason, base in rows:
        if state in {"missing", "skipped"} or reason in {
            "duplicate",
            "missing",
            "different_source",
        }:
            target = ""
        destinations[target] += 1
        for address in [url, alias, *base.get("previous_urls", [])]:
            if address:
                key = path(address)
                targets[key] = target if targets.get(key, target) == target else ""
    # Never send a link to an unrelated draft with the same proposed slug.
    targets = {k: v if destinations[v] == 1 else "" for k, v in targets.items()}
    # A permalink that already matches the new path needs no redirect at all.
    edges = {key: value for key, value in targets.items() if key != value}
    return Routes(urlsplit(job.site).netloc, targets, redirect_issues(edges))


async def entries(
    session: AsyncSession, job: WordPressJob, kind: str, *, redirects: bool = False
) -> AsyncIterator[Entry]:
    graph = await routes(session, job) if kind in ("all", "link") or redirects else None
    stmt = select(WordPressRecord).where(WordPressRecord.job_id == job.id)
    if kind in ("page", "post"):
        stmt = stmt.where(WordPressRecord.kind == kind)
    stmt = stmt.order_by(WordPressRecord.kind, WordPressRecord.wp_id).execution_options(
        yield_per=128
    )
    stream = await session.stream_scalars(stmt)
    async for row in stream:
        base = {
            "kind": row.kind,
            "wp_id": row.wp_id,
            "content_id": row.content_id,
            "version": row.baseline.get("version", 0),
        }
        if redirects and graph:
            for url in dict.fromkeys(
                [row.source_url, row.alias, *row.baseline.get("previous_urls", [])]
            ):
                if not url:
                    continue
                state, target, reason = graph.link(url)
                yield {
                    **base,
                    "source_url": url,
                    "target_url": target,
                    "state": state,
                    "reason": reason,
                }
            continue
        if kind in ("all", row.kind):
            yield {
                **base,
                "source_url": row.source_url,
                "target_url": row.target_url,
                "state": row.state,
                "reason": row.reason,
            }
        if kind in ("all", "image"):
            for src, (state, dst, code) in row.images.items():
                yield {
                    **base,
                    "kind": "image",
                    "source_url": src,
                    "target_url": dst,
                    "state": state,
                    "reason": code,
                }
        if kind in ("all", "link") and graph:
            for src in row.links:
                state, target, reason = graph.link(src)
                yield {
                    **base,
                    "kind": "link",
                    "source_url": src,
                    "target_url": target,
                    "state": state,
                    "reason": reason,
                }


async def report(
    session: AsyncSession, job: WordPressJob, kind: str, state: str, offset: int, limit: int
) -> Entry:
    if kind in ("post", "page"):
        filters = [WordPressRecord.job_id == job.id, WordPressRecord.kind == kind]
        groups = await session.execute(
            select(WordPressRecord.state, func.count())
            .where(*filters)
            .group_by(WordPressRecord.state)
        )
        grouped = dict(groups.tuples().all())
        if state:
            filters.append(WordPressRecord.state == state)
        query = select(WordPressRecord).where(*filters).order_by(WordPressRecord.wp_id)
        subset = await session.scalars(query.offset(offset).limit(limit))
        rows = [
            {
                "kind": row.kind,
                "wp_id": row.wp_id,
                "content_id": row.content_id,
                "version": row.baseline.get("version", 0),
                "source_url": row.source_url,
                "target_url": row.target_url,
                "state": row.state,
                "reason": row.reason,
            }
            for row in subset
        ]
        return {
            "total": grouped.get(state, 0) if state else sum(grouped.values()),
            "counts": grouped,
            "items": rows,
        }
    counts: Counter[str] = Counter()
    items = []
    total = 0
    async for entry in entries(session, job, kind):
        counts[entry["state"]] += 1
        if not state or state == entry["state"]:
            if offset <= total < offset + limit:
                items.append(entry)
            total += 1
    return {"total": total, "items": items, "counts": counts}


def _cell(value: Any) -> str:
    s = str(value)
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s


async def _stream(job: WordPressJob, redirects: bool) -> AsyncIterator[str]:
    # StreamingResponse can outlive a FastAPI dependency session.
    async with get_session_context() as session:
        buf = io.StringIO()
        buf.write("\ufeff")
        writer = csv.writer(buf)
        writer.writerow(FIELDS)
        async for entry in entries(session, job, "all", redirects=redirects):
            writer.writerow([_cell(entry[field]) for field in FIELDS])
            if buf.tell() >= 32768:
                yield buf.getvalue()
                buf.seek(0)
                buf.truncate(0)
        yield buf.getvalue()


def download(job: WordPressJob, *, redirects: bool, headers: dict[str, str]) -> Response:
    name = "redirects" if redirects else "report"
    return StreamingResponse(
        _stream(job, redirects),
        media_type="text/csv",
        headers={
            **headers,
            "Content-Disposition": f'attachment; filename="wordpress-{name}-{job.id}.csv"',
        },
    )


async def summary(
    session: AsyncSession, job: WordPressJob, info: Entry, headers: dict[str, str]
) -> Response:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    async for entry in entries(session, job, "all"):
        counts[entry["kind"]][entry["state"]] += 1
    redirects: Counter[str] = Counter()
    async for entry in entries(session, job, "all", redirects=True):
        redirects[entry["state"]] += 1
    result = await session.scalars(
        select(WordPressBatch)
        .where(WordPressBatch.job_id == job.id)
        .order_by(WordPressBatch.number)
    )
    ledger = [
        {
            k: getattr(b, k)
            for k in (
                "number",
                "phase",
                "collection",
                "page",
                "first_id",
                "last_id",
                "counts",
                "created_at",
            )
        }
        for b in result
    ]
    data = {
        "job": info,
        "by_kind": counts,
        "redirects": redirects,
        "batches": ledger,
        "published_by_import": False,
        "domain_switched": False,
        "live_http_checked": False,
    }
    return JSONResponse(
        jsonable_encoder(data),
        headers={
            **headers,
            "Content-Disposition": f'attachment; filename="wordpress-summary-{job.id}.json"',
        },
    )
