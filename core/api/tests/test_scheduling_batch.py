"""Bursts of approved releases, retries, competing claims and slow receivers."""

import asyncio
from collections import Counter
from datetime import timedelta

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import select

from app.api import editorial
from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.core_models import Content, User
from app.db.models.audit import AuditLog
from app.db.models.content_version import ContentVersion
from app.db.models.editorial import EditorialRevision
from app.db.models.webhook import WebhookDelivery
from app.db.session import get_session_context
from app.services import events, scheduling
from app.services.scheduling import process_due_content, scheduled_effects
from tests.test_events import add_webhook
from tests.test_sync_jobs import configure_theme, queue


async def seed_scheduled(count):
    start = utc_now() + timedelta(hours=1)
    end = start + timedelta(hours=1)
    async with get_session_context() as session:
        actor = await session.scalar(select(User.id))
        for i in range(count):
            slug = f"batch-{i:03}"
            revision = EditorialRevision(
                id=f"rev-{slug}",
                number=1,
                base_version=1,
                author=actor,
                reviewer=actor,
                scheduled_by=actor,
                publish_at=start,
                state="scheduled",
                data={
                    "fields": {"title": slug, "body": "Approved"},
                    "meta": {},
                    "translations": {},
                },
            )
            session.add(
                Content(
                    id=slug,
                    slug=slug,
                    content_type_id="post",
                    created_by=actor,
                    updated_by=actor,
                    unpublish_at=end,
                    fields={"title": "Private", "body": "Draft"},
                    revisions=[revision],
                )
            )
        await session.commit()
    return start, end


async def test_101_equal_deadlines_with_blocked_callbacks(api, monkeypatch):
    client, headers = api
    count = 101
    start, end = await seed_scheduled(count)
    configure_theme(monkeypatch)
    names = ["content.published", "content.updated", "content.unpublished"]
    add_webhook(client, headers, names)
    unblock = asyncio.Event()
    called = Counter()

    async def slow(deliveries, snapshot, previous_slug=None):
        await unblock.wait()
        called.update((snapshot["id"], event) for event in deliveries)

    monkeypatch.setattr(events, "handle_content_event", slow)
    monkeypatch.setattr(scheduling, "handle_content_event", slow)
    last = "/api/content/post/batch-100"
    assert client.get(last).status_code == 404
    # Keep every callback blocked across both ticks, as in the long-running worker.
    async with scheduled_effects() as effects:
        try:
            async with asyncio.timeout(90):
                assert await process_due_content(start, effects=effects) == count
                assert client.get(last).json()["fields"]["body"] == "Approved"
                assert await process_due_content(end, effects=effects) == count
                assert client.get(last).status_code == 404
                assert await process_due_content(end, effects=effects) == 0
                assert not called
                async with get_session_context() as session:
                    versions = Counter(await session.scalars(select(ContentVersion.change_type)))
                    assert versions == {"publish": count, "unpublish": count}
                    actions = Counter(await session.scalars(select(AuditLog.action)))
                    assert actions["editorial.publish"] == actions["content.unpublish"] == count
                    deliveries = Counter(await session.scalars(select(WebhookDelivery.event_type)))
                    assert deliveries == dict.fromkeys(names, count)
                assert Counter(job.channel for job in await queue()) == {
                    "theme": count * 2,
                    "search": count * 2,
                }
        finally:
            unblock.set()
    assert called == {(f"batch-{i:03}", event): 1 for i in range(count) for event in names}


async def test_transient_first_page_does_not_starve_later_revisions(api, monkeypatch):
    start, _ = await seed_scheduled(5)
    monkeypatch.setattr(scheduling, "PAGE_SIZE", 2)
    before = editorial.plugins_before_save
    attempts = Counter()

    async def transient(*args, **kwargs):
        slug = kwargs["slug"]
        attempts[slug] += 1
        if slug in ("batch-000", "batch-001") and attempts[slug] == 1:
            raise HTTPException(503)
        return await before(*args, **kwargs)

    monkeypatch.setattr(editorial, "plugins_before_save", transient)
    assert await process_due_content(start) == 3
    assert attempts == {f"batch-{i:03}": 1 for i in range(5)}
    assert await process_due_content(start) == 2
    assert await process_due_content(start) == 0


async def test_postgres_busy_rows_are_skipped_and_not_lost(api):
    if not get_settings().database_url.startswith("postgresql"):
        pytest.skip("PostgreSQL row locks")
    start, end = await seed_scheduled(4)
    async with get_session_context() as locker:
        await locker.get(Content, "batch-000", with_for_update=True)
        await locker.get(EditorialRevision, "rev-batch-001", with_for_update=True)
        async with asyncio.timeout(15):
            assert await process_due_content(start) == 2
    assert await process_due_content(start) == 2
    async with get_session_context() as locker:
        await locker.get(Content, "batch-001", with_for_update=True)
        async with asyncio.timeout(15):
            assert await process_due_content(end) == 3
    assert await process_due_content(end) == 1
    assert await process_due_content(end) == 0


async def test_busy_expired_revision_keeps_its_window_until_closed_atomically(api):
    if not get_settings().database_url.startswith("postgresql"):
        pytest.skip("PostgreSQL row locks")
    _, end = await seed_scheduled(2)
    async with get_session_context() as locker:
        await locker.get(EditorialRevision, "rev-batch-000", with_for_update=True)
        async with asyncio.timeout(15):
            assert await process_due_content(end) == 1
        untouched = await locker.get(Content, "batch-000")
        assert untouched.version == 1 and untouched.unpublish_at == end
    assert await process_due_content(end) == 1
    assert not await queue()
    async with get_session_context() as session:
        states = list(await session.scalars(select(EditorialRevision.state)))
        assert states == ["changes", "changes"]


async def test_worker_cancellation_releases_inflight_callbacks():
    started = asyncio.Event()
    stopped = asyncio.Event()

    async def slow():
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    async def run():
        async with scheduled_effects() as effects:
            tasks = BackgroundTasks()
            tasks.add_task(slow)
            await effects.put(("test", tasks))
            await asyncio.Event().wait()

    worker = asyncio.create_task(run())
    await asyncio.wait_for(started.wait(), timeout=5)
    worker.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(worker, timeout=5)
    assert stopped.is_set()
