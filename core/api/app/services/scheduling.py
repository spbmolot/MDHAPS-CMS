"""Scheduled publishing, window expiry and post-commit notifications.

Each tick only reads candidate keys and schedule metadata. The transaction
applying a change rechecks the current row and owns its audit and outbox writes.
"""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import BackgroundTasks
from sqlalchemy import Row, Select, and_, exists, or_, select, tuple_, update

from app.config import get_settings
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.core.logging import get_logger
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content
from app.db.models.content_version import ContentVersion
from app.db.models.editorial import EditorialRevision
from app.db.session import get_session_context
from app.services.audit import record_audit
from app.services.editorial_policy import require_review
from app.services.events import handle_content_event
from app.services.search_indexer import content_to_dict
from app.services.sync_jobs import enqueue_content
from app.services.webhook_delivery import get_webhook_delivery_service

logger = get_logger(__name__)

PAGE_SIZE = 64
POSTGRES_WORKERS = 4
Effects = asyncio.Queue[tuple[str, BackgroundTasks]]


async def _deliver(effects: Effects) -> None:
    while True:
        key, background = await effects.get()
        try:
            await background()
        except Exception as exc:
            logger.error("Scheduled side effects failed", key=key, error=type(exc).__name__)
        finally:
            effects.task_done()


@asynccontextmanager
async def scheduled_effects(existing: Effects | None = None):
    """A bounded pool shared across ticks. Standalone calls drain it before returning."""
    if existing is not None:
        yield existing
        return

    effects = Effects(maxsize=256)
    workers = [asyncio.create_task(_deliver(effects)) for _ in range(4)]
    try:
        yield effects
        await effects.join()
    finally:
        # On shutdown, outstanding webhooks and sync jobs still live in the DB.
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)


async def _candidates(query: Select, keys: tuple):
    """Advance past failed and locked rows too. OFFSET would skip rows after commits."""
    query = query.order_by(*keys).limit(PAGE_SIZE)
    page = query
    while True:
        async with get_session_context() as session:
            rows = (await session.execute(page)).all()
        for row in rows:
            yield row
        if len(rows) < PAGE_SIZE:
            return
        cursor = tuple(rows[-1]._mapping[key] for key in keys)
        page = query.where(tuple_(*keys) > cursor)


async def process_candidates(
    query: Select,
    keys: tuple,
    apply: Callable[[Row], Awaitable[BackgroundTasks | None]],
    effects: Effects,
) -> int:
    """Read one short page at a time. Each mutation owns its own transaction."""
    candidates = _candidates(query, keys)
    read = asyncio.Lock()

    async def consume() -> int:
        count = 0
        while True:
            async with read:
                row = await anext(candidates, None)
            if row is None:
                return count
            try:
                background = await apply(row)
            except Exception as exc:
                logger.error("Scheduled transition failed", key=row.id, error=type(exc).__name__)
                continue
            if background is not None:
                count += 1
                if background.tasks:
                    await effects.put((row.id, background))

    # SQLite has one writer. PostgreSQL workers skip busy rows during the claim.
    size = 1 if get_settings().database_url.startswith("sqlite") else POSTGRES_WORKERS
    async with asyncio.TaskGroup() as group:
        workers = [group.create_task(consume()) for _ in range(size)]
    return sum(worker.result() for worker in workers)


def _snapshot_scheduled_transition(content: Content, action: str) -> ContentVersion:
    """Snapshot the post-transition state; NULL created_by means the system actor."""
    return ContentVersion(
        content_id=content.id,
        version=content.version,
        content_type_id=content.content_type_id,
        slug=content.slug,
        status=content.status,
        fields=content.fields or {},
        meta=content.meta,
        change_type=action,
        change_summary=f"scheduled {action} executed by scheduler",
        created_by=None,
    )


async def _expire_revisions(session, content: Content, end: datetime, now: datetime) -> bool:
    """Return missed releases for review in the same transaction as the window close."""
    rows = await session.scalars(
        select(EditorialRevision)
        .where(
            EditorialRevision.content_id == content.id,
            EditorialRevision.state == "scheduled",
            EditorialRevision.publish_at <= now,
        )
        # A busy revision must roll back the whole close. SKIP LOCKED here
        # could clear unpublish_at while leaving its release scheduled.
        .with_for_update(nowait=True)
    )
    expired = False
    for row in rows:
        record_audit(
            session,
            None,
            "editorial.schedule_expired",
            "content",
            content.id,
            {
                "revision": row.number,
                "publish_at": normalize_datetime_to_utc(row.publish_at),
                "unpublish_at": end,
            },
        )
        row.state = "changes"
        row.note = "Publication window expired"
        row.publish_at = None
        row.scheduled_by = None
        # Only the schedule/status changed. Never rebase across a concurrent edit.
        if row.base_version == content.version - 1:
            row.base_version = content.version
        expired = True
    return expired


async def _apply_due_transition(
    candidate, action: str, clock: Callable[[], datetime]
) -> BackgroundTasks | None:
    """Apply one transition atomically and return only committed callbacks."""
    content_id = candidate.id
    end = normalize_datetime_to_utc(candidate.unpublish_at)
    now = clock()
    background = BackgroundTasks()
    async with get_session_context() as session:
        available = (
            select(Content.id)
            .where(Content.id == content_id)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        statement = update(Content).where(
            Content.id == available,
            Content.version == candidate.version,
            Content.status == candidate.status,
        )
        if action == "publish":
            # Jobs created before independent review was enabled cannot bypass it.
            if await require_review(session):
                return None
            statement = statement.where(
                Content.status == "draft",
                Content.publish_at <= now,
                or_(Content.unpublish_at.is_(None), Content.unpublish_at > now),
            ).values(
                status="published",
                published_at=now,
                publish_at=None,
                version=Content.version + 1,
                updated_at=now,
            )
        else:
            statement = statement.where(Content.unpublish_at <= now).values(
                status="draft",
                published_at=None,
                publish_at=None,
                unpublish_at=None,
                version=Content.version + 1,
                updated_at=now,
            )

        result = await session.execute(statement.returning(Content))
        content = result.scalar_one_or_none()
        if content is None:
            # Another worker (or a manual edit) changed the row after it was
            # selected as a candidate. The conditional UPDATE matched nothing,
            # so there is exactly nothing to do here.
            return None

        if action == "publish":
            from app.services.themes import check_page_release

            await check_page_release(
                session, content.content_type_id, content.fields, content.id, slug=content.slug
            )
            event = WebhookEvent.CONTENT_PUBLISHED
        else:
            expired = await _expire_revisions(session, content, end, now)
            if action == "schedule_expired" and not candidate.publish_at and not expired:
                # A concurrent editor cancelled the only scheduled release.
                return None
            event = WebhookEvent.CONTENT_UNPUBLISHED
        session.add(_snapshot_scheduled_transition(content, action))
        if action == "schedule_expired":
            # A missed publication never became public. Emit no webhook, plugin
            # call, search job or theme revalidation for the expired draft.
            record_audit(
                session,
                None,
                "content.schedule_expired",
                "content",
                content.id,
                {
                    "version": content.version,
                    "scheduled": True,
                    "publish_at": normalize_datetime_to_utc(candidate.publish_at),
                    "unpublish_at": end,
                },
            )
            await session.commit()
            return background
        record_audit(
            session,
            None,
            f"content.{action}",
            "content",
            content.id,
            payload={**content_to_dict(content), "scheduled": True},
        )
        snapshot = content_to_dict(content)
        deliveries = await get_webhook_delivery_service().enqueue(
            session, [event], "content", content.id, snapshot
        )
        enqueue_content(session, snapshot)
        if action == "publish" and end is not None and end <= clock():
            # A slow check outlived the window. Roll back the entire transition
            # including staged events. The next tick records the missed window.
            return None
        await session.commit()

    background.add_task(handle_content_event, deliveries, snapshot)
    logger.info("Scheduled content transition applied", content_id=content_id, action=action)
    return background


async def process_due_content(
    now: datetime | None = None, *, effects: Effects | None = None
) -> int:
    """Process one scheduler tick and return the number of applied transitions.

    Errors are isolated per content row: a broken row, a database conflict or a
    side-effect failure is logged and does not prevent the remaining rows (or
    future ticks) from being processed.
    """
    fixed_time = normalize_datetime_to_utc(now)

    def clock() -> datetime:
        return fixed_time or utc_now()

    now = clock()

    editorial_due = exists().where(
        EditorialRevision.content_id == Content.id,
        EditorialRevision.state == "scheduled",
        EditorialRevision.publish_at <= now,
    )
    query = select(
        Content.id,
        Content.status,
        Content.version,
        Content.publish_at,
        Content.unpublish_at,
    ).where(
        or_(
            and_(Content.status == "draft", Content.publish_at <= now),
            and_(
                Content.unpublish_at <= now,
                or_(Content.status == "published", editorial_due),
            ),
        )
    )

    async def apply(candidate):
        current = clock()
        end = normalize_datetime_to_utc(candidate.unpublish_at)
        if candidate.status == "published":
            action = "unpublish"
        elif end is not None and end <= current:
            action = "schedule_expired"
        else:
            action = "publish"
        return await _apply_due_transition(candidate, action, clock)

    from app.api.editorial import run_due

    async with scheduled_effects(effects) as queue:
        processed = await process_candidates(query, (Content.id,), apply, queue)
        return processed + await run_due(fixed_time, effects=queue)


async def scheduler_loop(interval_seconds: float) -> None:
    """Run scheduler ticks forever; cancellation ends the task without cleanup noise."""
    logger.info("Content scheduler started", interval_seconds=interval_seconds)
    async with scheduled_effects() as effects:
        while True:
            try:
                processed = await process_due_content(effects=effects)
                if processed:
                    logger.info("Content scheduler tick completed", processed=processed)
            except Exception as e:  # noqa: BLE001 - the loop must survive a failed tick
                logger.error("Content scheduler tick failed", error=str(e))
            await asyncio.sleep(interval_seconds)
