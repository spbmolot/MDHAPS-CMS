"""A committed WordPress page and its cursor form one transaction on both databases."""

import asyncio
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError
from starlette.concurrency import run_in_threadpool

from app.core.datetimes import utc_now
from app.core.logging import get_logger
from app.db.core_models import Role, User
from app.db.models.wp_jobs import WordPressBatch, WordPressJob, WordPressRecord
from app.db.session import get_session_context
from app.security.auth import TokenData
from app.security.permissions import role_permissions
from app.services import (
    domain_migration,
    domain_proof,
    transfer_images,
    transfer_stage,
    wp_apply,
    wp_reports,
    wp_source,
)
from app.services.audit import record_audit

log = get_logger(__name__)


@dataclass
class RunCache:
    """Optional accelerators, discarded on resume. Never store image bytes here."""

    targets: dict[str, str] | None = None
    featured: dict[int, str] = field(default_factory=dict)
    images: dict[str, str] = field(default_factory=dict)
    generation: int = 0
    job_id: str = ""


def allowed(user: TokenData, media: bool) -> bool:
    return (
        user.auth_type == "user"
        and user.can("settings:manage")
        and user.can("content:write")
        and (not media or user.can("media:write:own"))
    )


async def actor(session: AsyncSession, job: WordPressJob) -> TokenData:
    row = (
        await session.execute(
            select(User.email, Role.name, Role.permissions)
            .join(Role, User.role_id == Role.id)
            .where(User.id == job.owner, User.is_active.is_(True))
        )
    ).one_or_none()
    if row:
        user = TokenData(
            user_id=job.owner,
            email=row.email,
            role=row.name,
            permissions=role_permissions(row.name, row.permissions),
            exp=utc_now() + timedelta(minutes=5),
        )
        if allowed(user, job.media):
            return user
    raise HTTPException(403, "permissions_changed")


def halt(job: WordPressJob, code: str) -> None:
    job.status = "paused"
    job.active_owner = None
    job.error = code
    job.generation += 1


async def _current(
    session: AsyncSession, job_id: str, generation: int, *, lock: bool = False
) -> WordPressJob:
    stmt = select(WordPressJob).where(WordPressJob.id == job_id)
    job = await session.scalar(stmt.with_for_update() if lock else stmt)
    if not job or job.status != "running" or job.generation != generation:
        raise HTTPException(409, "interrupted")
    return job


async def _before_request(job: WordPressJob) -> None:
    # A pause, cancellation or revoked role must also interrupt a long media batch.
    async with get_session_context() as session:
        current = await _current(session, job.id, job.generation)
        await actor(session, current)


def _guard_budget(job: WordPressJob, budget: transfer_stage.RequestBudget) -> None:
    ticket = budget.before_request

    def check() -> None:
        if budget.state.get("proof_until", 0) <= time.time():
            raise HTTPException(410, "proof_expired")
        pending = asyncio.run_coroutine_threadsafe(_before_request(job), budget.loop)
        try:
            pending.result(timeout=8)
        except TimeoutError as exc:
            pending.cancel()
            raise HTTPException(503, "transfer_busy") from exc
        ticket()

    budget.before_request = check  # type: ignore[method-assign]


def baseline(data: dict[str, Any]) -> wp_apply.Baseline:
    return wp_apply.Baseline(**{k: v for k, v in data.items() if k != "previous_urls"})


async def targets_for(session: AsyncSession, job: WordPressJob) -> dict[str, str]:
    graph = await wp_reports.routes(session, job)
    return {
        "https://" + graph.host + key: target for key, target in graph.targets.items() if target
    }


async def _records(
    session: AsyncSession, job: WordPressJob, page: wp_source.Page
) -> dict[int, WordPressRecord]:
    query = select(WordPressRecord).where(
        WordPressRecord.job_id == job.id, WordPressRecord.kind == page.collection[:-1]
    )
    if job.phase == "apply":
        # A deleted and a newly restored post can leave X-WP-Total unchanged.
        # Verify the exact next slice of the most recently reviewed inventory.
        query = (
            query.where(
                WordPressRecord.seen == job.scan, WordPressRecord.wp_id > job.cursor.get("last", 0)
            )
            .order_by(WordPressRecord.wp_id)
            .limit(job.batch_size)
        )
    else:
        query = query.where(WordPressRecord.wp_id.in_([i.wp_id for i in page.items]))
    return {r.wp_id: r for r in await session.scalars(query)}


def _match_plan(rows: dict[int, WordPressRecord], page: wp_source.Page) -> None:
    if list(rows) != [item.wp_id for item in page.items]:
        raise HTTPException(409, "source_changed")
    for item in page.items:
        old = rows.get(item.wp_id)
        if not old or old.observed != item.source_hash or old.source_url != item.source_url:
            raise HTTPException(409, "source_changed")


def _images(
    item: wp_apply.Item,
    record: WordPressRecord,
    page: wp_source.Page,
    local: dict[str, str],
    job: WordPressJob,
) -> dict[str, list[str]]:
    result = {}
    for src in item.images:
        if page.errors.get(src) == "excluded":
            saved = (record.images or {}).get(src)
            result[src] = saved if saved and saved[0] == "imported" else ["excluded", "", "excluded"]
        elif src in local:
            result[src] = ["imported", local[src], ""]
        elif not job.media:
            result[src] = ["excluded", "", "media_disabled"]
        elif src in page.errors:
            code = page.errors[src]
            result[src] = ["external" if code == "external" else "unavailable", "", code]
        elif job.phase == "recheck" and record.images and src in record.images:
            result[src] = record.images[src]
        else:
            result[src] = ["pending", "", "pending"]
    return result


async def _persist(
    session: AsyncSession,
    job: WordPressJob,
    user: TokenData,
    page: wp_source.Page,
    cache: RunCache,
    requests: int,
    background: BackgroundTasks,
) -> None:
    rows = await _records(session, job, page)
    previous = {(r.kind, r.wp_id): baseline(r.baseline) for r in rows.values() if r.baseline}
    local: dict[str, str] = {}
    pending: dict[Path, bytes] = {}
    if job.phase == "apply":
        _match_plan(rows, page)
        local, pending = await wp_source.promote(session, user, background, job, page, cache.images)
        results = (
            await wp_apply.apply_batch(
                session, user, background, page.items, previous, cache.targets or {}, local
            )
            if page.items
            else []
        )
    else:
        results = await wp_apply.compare_batch(session, page.items, previous) if page.items else []
        if job.phase == "inventory":
            for result in results:
                if result.state == "new":
                    result.state = "planned"

    counts: Counter[str] = Counter()
    for item, result in zip(page.items, results, strict=True):
        record = rows.get(item.wp_id)
        if not record:
            record = WordPressRecord(job_id=job.id, kind=item.kind, wp_id=item.wp_id)
            session.add(record)
        old_urls = list((record.baseline or {}).get("previous_urls", []))
        if (
            record.baseline
            and record.source_url != item.source_url
            and record.source_url not in old_urls
        ):
            old_urls.append(record.source_url)
        record.seen = job.scan
        record.source_url, record.alias = item.source_url, item.alias
        record.slug, record.observed = item.slug, item.source_hash
        record.state, record.reason = result.state, result.reason
        record.links = item.links
        record.images = _images(item, record, page, local, job)
        record.target_url = result.target_url
        if result.content_id and result.state in ("created", "updated", "unchanged"):
            record.content_id = result.content_id
            record.baseline = asdict(
                wp_apply.Baseline(
                    result.content_id,
                    result.version,
                    result.source_hash,
                    result.target_url,
                    result.content_hash,
                )
            )
        if old_urls:
            record.baseline = {**record.baseline, "previous_urls": old_urls}
        counts[record.state] += 1

    last = page.items[-1].wp_id if page.items else 0
    job.processed += len(page.items)
    job.batches += 1
    job.requests += requests
    session.add(
        WordPressBatch(
            job_id=job.id,
            number=job.batches,
            phase=job.phase,
            collection=page.collection,
            page=page.number,
            first_id=page.items[0].wp_id if page.items else 0,
            last_id=last,
            counts=dict(counts),
        )
    )
    totals = {**job.cursor.get("totals", {}), page.collection: page.total}
    job.total = sum(totals.values())
    index = job.cursor.get("index", 0)
    done = page.number * job.batch_size >= page.total
    if done:
        index += 1
    job.cursor = {
        "index": index,
        "totals": totals,
        "pages": 0 if done else page.number,
        "last": 0 if done else last,
        "total": 0 if done else page.total,
    }
    if index == len(wp_source.collections(job)):
        if job.phase == "recheck":
            # Autoflush is off. Include this last page when looking for removals.
            await session.flush()
            await session.execute(
                update(WordPressRecord)
                .where(WordPressRecord.job_id == job.id, WordPressRecord.seen != job.scan)
                .values(state="missing", reason="source_removed", target_url="")
            )
        job.status = "completed" if job.phase == "apply" else "ready"
        job.active_owner = None
        record_audit(
            session,
            user,
            "transfer.wordpress." + job.phase,
            "transfer",
            job.id,
            {"processed": job.processed, "batches": job.batches},
        )
    # The version predicate fences out a second worker, even on SQLite.
    await transfer_images.commit(session, pending)
    cache.images.update(local)


async def _step(job_id: str, generation: int, cache: RunCache) -> bool:
    if (cache.job_id, cache.generation) != (job_id, generation):
        cache.job_id, cache.generation = job_id, generation
        cache.images.clear()
        cache.featured.clear()
        cache.targets = None
    async with get_session_context() as session:
        job = await _current(session, job_id, generation)
        await actor(session, job)
        if job.phase == "apply" and cache.targets is None:
            cache.targets = await targets_for(session, job)
    state = await wp_source.authority(job.owner, job.stage_id, job.site)
    budget = domain_migration.budget_for(job.owner, state)
    _guard_budget(job, budget)
    page, remote = await run_in_threadpool(wp_source.fetch, job, budget, cache.featured)
    if job.phase == "apply" and job.media and any(item.images for item in page.items):
        async with get_session_context() as session:
            rows = await _records(session, job, page)
            _match_plan(rows, page)
            previous = {
                (r.kind, r.wp_id): baseline(r.baseline) for r in rows.values() if r.baseline
            }
            plan = await wp_apply.compare_batch(session, page.items, previous)
            allowed_urls = {
                url
                for item, result in zip(page.items, plan, strict=True)
                if result.state in {"new", "changed", "unchanged"}
                for url in item.images
            }
            for item in page.items:
                for url in item.images:
                    if url not in allowed_urls:
                        page.errors[url] = "excluded"
        await run_in_threadpool(wp_source.download, page, remote, cache.images)
    # A new challenge or cancellation invalidates this batch before any local write.
    fresh = await transfer_stage.read(job.owner, job.stage_id)
    if fresh["revision"] != budget.state["revision"] or fresh["state"] != "verified":
        raise HTTPException(409, "transfer_busy")
    if fresh["proof_until"] <= time.time():
        raise HTTPException(410, "proof_expired")
    background = BackgroundTasks()
    async with get_session_context() as session:
        current = await _current(session, job_id, generation, lock=True)
        if current.revision != job.revision:
            return False
        user = await actor(session, current)
        await _persist(
            session, current, user, page, cache, fresh["requests"] - state["requests"], background
        )
    try:
        await background()
    except Exception:
        log.warning("WordPress post-commit delivery failed", job_id=job_id)
    return current.status == "running"


async def process_batch(job_id: str, generation: int, cache: RunCache | None = None) -> bool:
    """True only when another batch is required. No raw remote exceptions in the report."""
    try:
        return await _step(job_id, generation, cache or RunCache())
    except StaleDataError:
        return False
    except Exception as exc:
        code = "source_unavailable"
        if isinstance(exc, domain_proof.ProofError):
            code = "proof_failed"
        elif isinstance(exc, HTTPException):
            if exc.detail == "interrupted":
                return False
            code = "proof_expired" if exc.detail == "stage_missing" else str(exc.detail)
            if code not in {
                "proof_expired",
                "transfer_limit",
                "invalid_export",
                "source_changed",
                "too_large",
                "too_many",
                "permissions_changed",
                "invalid_stage",
                "transfer_busy",
                "site_mismatch",
            }:
                code = "invalid_job"
        elif not isinstance(exc, domain_proof.ExportError | OSError):
            log.warning("WordPress batch interrupted", job_id=job_id, error=type(exc).__name__)
            code = "invalid_job"
        async with get_session_context() as session:
            job = await session.get(WordPressJob, job_id, with_for_update=True)
            if job and job.generation == generation and job.status == "running":
                halt(job, code)
                await session.commit()
        return False


async def run(job_id: str, generation: int) -> None:
    cache = RunCache()
    while await process_batch(job_id, generation, cache):
        await asyncio.sleep(0)
