"""Transactional, at-least-once synchronization of search and Next.js.

Search has one leased writer across API processes. This keeps a locale
rebuild from overtaking a newer update. A retry reads the current content, not
the editor's old snapshot. No DB connection is held during network calls.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, nullcontext
from datetime import datetime, timedelta
from uuid import NAMESPACE_URL, uuid4, uuid5

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import revalidation, search
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.core.logging import get_logger
from app.db.models.sync_job import SyncJob
from app.db.session import get_session_context

logger = get_logger(__name__)
CHANNELS = ("search", "theme")
POLL_SECONDS = 0.5
THEME_CONCURRENCY = 4
SEARCH_BATCH_SIZE = 100
# Many edits can describe the same document. Bound both the queue scan and
# the (more expensive) number of distinct documents read in all locales.
SEARCH_QUEUE_WINDOW = 5 * SEARCH_BATCH_SIZE


class LeaseLost(RuntimeError):
    pass


def _deadline() -> datetime:
    return utc_now() + timedelta(seconds=get_settings().sync_lease_seconds)


@asynccontextmanager
async def _lease_session() -> AsyncIterator[AsyncSession]:
    """Pool checkout can itself outlast the lease. Read the clock afterwards."""
    async with get_session_context() as session:
        await session.connection()
        yield session


def enabled_channels() -> tuple[str, ...]:
    """Configuration, never the outcome of the most recent network probe."""
    active = {"search": get_settings().search_enabled, "theme": theme_enabled()}
    return tuple(channel for channel in CHANNELS if active[channel])


def enqueue(session: AsyncSession, channel: str, **payload) -> str | None:
    if channel not in enabled_channels():
        return None
    job = SyncJob(id=str(uuid4()), channel=channel, payload=payload)
    session.add(job)
    return job.id


def theme_enabled() -> bool:
    settings = get_settings()
    return bool(settings.theme_revalidate_url and settings.revalidate_secret)


def enqueue_content(
    session: AsyncSession,
    content: dict,
    previous_slug: str | None = None,
    *,
    deleted: bool = False,
    refresh_theme: bool = True,
) -> list[str]:
    jobs = [enqueue(session, "search", action="delete" if deleted else "index",
                    content_id=content["id"], content_type=content["content_type_id"])]
    if refresh_theme and theme_enabled():
        jobs.append(enqueue(session, "theme", action="content", content_type=content["content_type_id"],
                            slug=content["slug"], previous_slug=previous_slug))
    return [job for job in jobs if job is not None]


def _index_payload(payload: object) -> bool:
    # A corrupt row must follow the ordinary per-job error path. Raising
    # during batch selection would strand the lease before _deliver_owned.
    return (
        isinstance(payload, dict)
        and payload.get("action") == "index"
        and isinstance(payload.get("content_id"), str)
        and bool(payload["content_id"])
        and (payload.get("content_type") is None or isinstance(payload["content_type"], str))
    )


async def _dispatch(job: SyncJob, followers: list[SyncJob]) -> revalidation.RevalidationResult | None:
    p = job.payload
    action = p["action"]
    if job.channel == "search":
        from app.services import search_indexer

        if action == "index" and not _index_payload(p):
            raise ValueError("Malformed search index job")
        if action == "reconcile":
            await search_indexer.index_content_group(p["items"])
        elif followers:
            await search_indexer.index_content_group({
                item.payload["content_id"]: item.payload.get("content_type")
                for item in (job, *followers)
            })
        elif action == "index":
            await search_indexer.index_content_in_search_indexes(p["content_id"])
        elif action == "delete":
            await search_indexer.delete_content_from_search_indexes(p["content_id"], p["content_type"])
        elif action == "locales":
            if p.get("configure_only"):
                await search_indexer.setup_content_indexes_from_database(p.get("content_type"))
            elif p.get("content_type"):
                await search_indexer.reindex(p["content_type"])
            else:
                await search_indexer.handle_locale_search_reindex()
        elif action == "delete_locale":
            await search_indexer.handle_deleted_locale_search_cleanup(p["locale"], p["types"])
        else:
            raise ValueError("Unknown search operation")
        return None

    if action == "content":
        return await revalidation.revalidate_content(p["content_type"], p["slug"], p.get("previous_slug"))
    if action == "tag":
        ok = await revalidation.revalidate_tag(p["value"])
    elif action == "path":
        ok = await revalidation.revalidate_path(p["value"])
    elif action == "all":
        ok = await revalidation.revalidate_all()
    else:
        raise ValueError("Unknown cache operation")
    value = p.get("value", "/")
    return revalidation.RevalidationResult([value] if ok else [], [] if ok else [value])


def _channel_conflict(error: IntegrityError) -> bool:
    # asyncpg puts the original server diagnostic behind its SQLAlchemy adapter.
    original = error.orig
    cause = original.__cause__ or original
    return (
        getattr(cause, "sqlstate", None) == "23505"
        and getattr(cause, "constraint_name", None) == "sync_jobs_active_channel_key"
    ) or str(original) == "UNIQUE constraint failed: sync_jobs.active_channel"


async def _claim(job_id: str) -> SyncJob | None:
    async with _lease_session() as session:
        # Expired leases are recovered by claiming that same job with a new
        # token. Only the token owner can acknowledge or reschedule it.
        # Skip an already visible writer in the same statement. Keep the
        # unique constraint for two workers racing on an initially free channel.
        other = SyncJob.__table__.alias("other_writer")
        busy = select(other.c.id).where(
            other.c.active_channel == "search", other.c.id != job_id
        ).exists()
        try:
            claim = (
                update(SyncJob)
                .where(
                    SyncJob.id == job_id,
                    SyncJob.due_at <= utc_now(),
                    SyncJob.channel.in_(enabled_channels()),
                    (SyncJob.channel != "search") | ~busy,
                )
                .values(active_channel=case((SyncJob.channel == "search", "search"), else_=None), lease_id=str(uuid4()),
                        due_at=_deadline())
                .returning(SyncJob)
            )
            job = await session.scalar(claim.where(SyncJob.lease_id.is_(None)))
            if job is None:
                job = await session.scalar(claim.where(SyncJob.lease_id.is_not(None)))
                if (job and job.channel == "search" and isinstance(job.payload, dict)
                        and not job.payload.get("_settlement")):
                    job.payload = {**job.payload, "_recovered": True}
            await session.commit()
            return job
        except IntegrityError as exc:
            await session.rollback()
            if not _channel_conflict(exc):
                raise
            return None


def _owned(job: SyncJob):
    return (SyncJob.id == job.id, SyncJob.lease_id == job.lease_id, SyncJob.due_at > utc_now())


async def _heartbeat(job: SyncJob) -> None:
    while True:
        await asyncio.sleep(get_settings().sync_lease_seconds / 3)
        async with _lease_session() as session:
            renewed = await session.execute(
                update(SyncJob).where(*_owned(job)).values(due_at=_deadline())
            )
            await session.commit()
            if not renewed.rowcount:
                return


def _settlement(job: SyncJob) -> dict:
    """Re-read the affected scope after requests from a dead writer have drained."""
    p = job.payload
    if p.get("content_id"):
        items = p.get("_batch") or {p["content_id"]: p.get("content_type")}
        return {"action": "reconcile", "items": items, "_settlement": True}
    return {key: value for key, value in p.items() if not key.startswith("_")} | {"_settlement": True}


async def _finish(
    job: SyncJob, error: str | None, followers: list[SyncJob] | None = None, *, reconcile: bool = False
) -> bool:
    """Only a live lease can acknowledge a group. Unclaimed rows survive a crash."""
    async with _lease_session() as session:
        if error is None and job.payload.get("_recovered"):
            # A killed worker cannot report its own late HTTP completion.
            # Keep the same row for one more read after successful takeover,
            # independent of repeated crashes or the duration of the rebuild.
            due = utc_now() + timedelta(seconds=max(search.TIMEOUT_SECONDS, get_settings().sync_lease_seconds))
            change = await session.execute(
                update(SyncJob).where(*_owned(job)).values(
                    payload=_settlement(job), attempts=0, last_error=None, due_at=due,
                    active_channel=None, lease_id=None,
                )
            )
        elif error is None:
            change = await session.execute(delete(SyncJob).where(*_owned(job)))
        else:
            delay = min(900, 5 * 2 ** min(job.attempts, 8))
            change = await session.execute(
                update(SyncJob).where(*_owned(job)).values(
                    attempts=job.attempts + 1, last_error=error[:100],
                    active_channel=None, lease_id=None, due_at=utc_now() + timedelta(seconds=delay),
                )
            )
            if change.rowcount:
                logger.warning("Synchronization postponed", job_id=job.id, channel=job.channel,
                               retry_seconds=delay, error=error)
        if not change.rowcount and reconcile and job.channel == "search":
            # A surviving old process can also report a completion beyond
            # the settlement window. Before it starts, the same row suffices.
            current = await session.get(SyncJob, job.id)
            if current is None or (current.payload.get("_settlement") and current.lease_id != job.lease_id
                                   and current.lease_id is not None):
                enqueue(session, "search", **_settlement(job))
        if change.rowcount and followers:
            ids = [item.id for item in followers]
            available = (SyncJob.id.in_(ids), SyncJob.lease_id.is_(None))
            if error is None:
                await session.execute(delete(SyncJob).where(*available))
            else:
                # Retry singly so one malformed document cannot starve a group.
                await session.execute(update(SyncJob).where(*available).values(
                    attempts=1, last_error=error[:100], due_at=utc_now() + timedelta(seconds=5),
                ))
        await session.commit()
        return bool(change.rowcount)


@asynccontextmanager
async def _running(job: SyncJob) -> AsyncIterator[None]:
    heartbeat = asyncio.create_task(_heartbeat(job))

    async def check_owner() -> None:
        if heartbeat.done():
            raise LeaseLost
        async with _lease_session() as session:
            if not await session.scalar(select(SyncJob.id).where(*_owned(job))):
                raise LeaseLost

    token = search.write_guard.set(check_owner) if job.channel == "search" else None
    try:
        yield
    finally:
        if token is not None:
            search.write_guard.reset(token)
        heartbeat.cancel()
        await asyncio.gather(heartbeat, return_exceptions=True)


async def _complete(job: SyncJob, error: str | None, followers: list[SyncJob]) -> bool:
    if await _finish(job, error, followers, reconcile=True):
        return True
    logger.warning("Expired synchronization lease", job_id=job.id, channel=job.channel)
    return False


async def _defer_setup(session: AsyncSession, payload: dict) -> None:
    """Another startup covers its own scope. A document update does not."""
    owner = await session.scalar(
        select(SyncJob.payload).where(SyncJob.active_channel == "search")
    )
    scope = payload["content_type"]
    if owner and owner.get("configure_only") and owner.get("content_type") in (None, scope):
        return
    # Concurrent starters blocked by a different writer need only one follow-up.
    job_id = str(uuid5(NAMESPACE_URL, f"mdhaps/search/setup/{scope!r}"))
    insert = sqlite_insert if session.get_bind().dialect.name == "sqlite" else pg_insert
    await session.execute(
        insert(SyncJob)
        .values(id=job_id, channel="search", payload=payload)
        .on_conflict_do_nothing(index_elements=[SyncJob.id])
    )


@asynccontextmanager
async def rebuild_lease(
    content_type: str | None, *, configure_only: bool = False
) -> AsyncIterator[bool]:
    """Only startup may delegate setup. Explicit rebuilds require an exclusive lease."""
    if not get_settings().search_enabled:
        raise RuntimeError("Search is disabled (SEARCH_ENABLED=false)")
    if search.write_guard.get() is not None:
        yield True
        return
    async with _lease_session() as session:
        # Older workers recognize "locales" and can still recover the lease
        # by rebuilding the same scope. New workers only refresh its settings.
        payload: dict = {"action": "locales", "content_type": content_type}
        if configure_only:
            payload["configure_only"] = True
        insert = sqlite_insert if session.get_bind().dialect.name == "sqlite" else pg_insert
        job = await session.scalar(
            insert(SyncJob)
            .values(
                channel="search", active_channel="search", lease_id=str(uuid4()),
                due_at=_deadline(), payload=payload,
            )
            .on_conflict_do_nothing(index_elements=[SyncJob.active_channel])
            .returning(SyncJob)
        )
        if job is None and configure_only:
            await _defer_setup(session, payload)
        await session.commit()
    if job is None:
        if not configure_only:
            raise RuntimeError("Search writer busy. Retry after the queue drains.")
        yield False
        return
    try:
        async with _running(job):
            yield True
    except Exception as exc:
        await _complete(job, type(exc).__name__, [])
        raise
    if not await _complete(job, None, []):
        raise LeaseLost


async def deliver(job_id: str) -> revalidation.RevalidationResult | None:
    job = await _claim(job_id)
    if job is None:
        return None
    return await _deliver_owned(job)


async def deliver_manual_theme(action: str, **payload) -> revalidation.RevalidationResult | None:
    # Reserve the first attempt in the insert. A concurrent worker must not
    # claim it before the caller gets a chance to report the actual response.
    async with _lease_session() as session:
        job = SyncJob(
            channel="theme", payload={"action": action, **payload},
            lease_id=str(uuid4()), due_at=_deadline(),
        )
        session.add(job)
        await session.commit()
    return await _deliver_owned(job)


async def _deliver_owned(
    job: SyncJob, *, followers: list[SyncJob] | None = None
) -> revalidation.RevalidationResult | None:
    followers = followers or []
    result = None
    error = None
    try:
        async with _running(job):
            result = await _dispatch(job, followers)
        if result is not None and result.failed:
            error = "ThemeRejected"
    except Exception as exc:
        # Never store URLs, third-party error text or credentials.
        error = type(exc).__name__
    # Cancellation or process death leaves the lease to expire.
    return result if await _complete(job, error, followers) else None


async def deliver_background(*job_ids: str | None) -> None:
    """The separate worker owns queued jobs when explicitly configured."""
    if not get_settings().sync_external_worker:
        await _deliver_batch(*job_ids)


async def _deliver_batch(*job_ids: str | None) -> None:
    for start in range(0, len(job_ids), THEME_CONCURRENCY):
        chunk = [i for i in job_ids[start:start + THEME_CONCURRENCY] if i is not None]
        for result in await asyncio.gather(*(deliver(i) for i in chunk), return_exceptions=True):
            if isinstance(result, Exception):
                logger.error("Synchronization worker interrupted", error=type(result).__name__)


async def _followers(job: SyncJob, limit: int) -> list[SyncJob]:
    # The unique active_channel on the leader prevents other workers from
    # claiming these rows. Read only after winning that lease, as another
    # writer may have consumed them between polling and claiming.
    if limit <= 0 or job.attempts or not _index_payload(job.payload) or job.payload.get("_settlement"):
        return []
    items = {job.payload["content_id"]: job.payload.get("content_type")}
    recovered = job.payload.get("_recovered")
    scope = job.payload.get("_batch") or items
    if not isinstance(scope, dict):
        return []
    async with get_session_context() as session:
        # Read a bounded FIFO prefix. Filtering out deletes, locale changes
        # or retries in SQL would allow a later edit to jump over them.
        query = (
            select(SyncJob)
            .where(SyncJob.channel == "search", SyncJob.due_at <= utc_now(), SyncJob.id != job.id)
            .order_by(SyncJob.due_at, SyncJob.id)
            .limit(min(limit, SEARCH_QUEUE_WINDOW - 1))
        )
        followers = []
        for row in await session.scalars(query):
            p = row.payload
            if (row.lease_id or row.attempts or not _index_payload(p)
                    or p.get("_recovered") or p.get("_settlement") or p.get("_batch")):
                break
            key, kind = p.get("content_id"), p.get("content_type")
            if key in items and items[key] != kind:
                break
            if recovered and (key not in scope or scope[key] != kind):
                break  # A second takeover must never expand the original repair scope.
            if key not in items and len(items) >= SEARCH_BATCH_SIZE:
                break
            items[key] = kind
            followers.append(row)
        if followers and not recovered:
            # Persist the repair scope before the first external write.
            # _finish acknowledges only these exact job IDs, never a newer edit.
            job.payload = {**job.payload, "_batch": items}
            saved = await session.execute(
                update(SyncJob).where(*_owned(job)).values(payload=job.payload)
            )
            await session.commit()
            if not saved.rowcount:
                raise LeaseLost
        return followers


async def process_due(channel: str, limit: int = SEARCH_BATCH_SIZE) -> int:
    # Retain pending work from an earlier configuration for when it is enabled again.
    if channel not in enabled_channels():
        return 0
    async with get_session_context() as session:
        if channel == "search" and await session.scalar(
            select(SyncJob.id).where(SyncJob.active_channel == "search", SyncJob.due_at > utc_now())
        ):
            return 0
        ids = list(await session.scalars(
            select(SyncJob.id).where(SyncJob.channel == channel, SyncJob.due_at <= utc_now())
            .order_by(SyncJob.active_channel.is_(None), SyncJob.due_at, SyncJob.id).limit(limit)
        ))
    if channel == "theme":
        await _deliver_batch(*ids)
        return len(ids)

    processed = 0
    done = set()
    for job_id in ids:
        if job_id in done:
            continue
        job = await _claim(job_id)
        if job is None:
            break
        followers = await _followers(job, limit - processed - 1)
        await _deliver_owned(job, followers=followers)
        done.update(item.id for item in followers)
        processed += 1 + len(followers)
        if processed >= limit:
            break
    return processed


async def worker(channel: str) -> None:
    limit = SEARCH_QUEUE_WINDOW if channel == "search" else SEARCH_BATCH_SIZE
    pool = revalidation.worker_client() if channel == "theme" else nullcontext()
    async with pool:
        while True:
            try:
                if await process_due(channel, limit=limit):
                    continue
            except Exception as exc:
                logger.error("Synchronization poll failed", channel=channel, error=type(exc).__name__)
            await asyncio.sleep(POLL_SECONDS)


async def retry_failed(session: AsyncSession) -> int:
    retry = await session.execute(
        update(SyncJob)
        .where(SyncJob.lease_id.is_(None), SyncJob.last_error.is_not(None),
               SyncJob.channel.in_(enabled_channels()))
        .values(due_at=utc_now())
    )
    return retry.rowcount


async def status(session: AsyncSession) -> dict:
    result = {}
    now = utc_now()
    for channel in CHANNELS:
        count, attempted, active, oldest = (await session.execute(
            select(func.count(), func.count(SyncJob.last_error), func.count(SyncJob.lease_id).filter(SyncJob.due_at > now),
                   func.min(SyncJob.created_at)).where(SyncJob.channel == channel)
        )).one()
        since = normalize_datetime_to_utc(oldest)
        result[channel] = {
            "enabled": channel in enabled_channels(),
            "pending": count, "retrying": attempted, "running": active,
            "oldest_seconds": max(0, int((now - since).total_seconds())) if since else 0,
        }
    return result
