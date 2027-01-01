import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core import search
from app.db.models.sync_job import SyncJob
from app.db.session import get_session_context
from app.services import search_indexer, sync_jobs


@pytest.mark.asyncio
async def test_cold_reader_never_changes_existing_settings_or_needs_writer(monkeypatch):
    indexes = Mock(return_value={"results": [SimpleNamespace(uid="post_en")], "total": 1})
    client = SimpleNamespace(get_indexes=indexes)
    monkeypatch.setattr(search, "_meili_client", client)
    monkeypatch.setattr(search, "_configured_client", None)
    monkeypatch.setattr(search, "_configured_content_indexes", set())
    monkeypatch.setattr(search, "_readable_content_indexes", set())
    setup = AsyncMock()
    monkeypatch.setattr(search_indexer, "setup_content_indexes", setup)
    for _ in range(2):
        await search_indexer.ensure_public_indexes(["post_en"])
    indexes.assert_called_once()
    setup.assert_not_awaited()
    assert not search._configured_content_indexes


@pytest.mark.asyncio
async def test_create_missing_public_index_rechecks_after_acquiring_writer(api, monkeypatch):
    probes = AsyncMock(side_effect=[{"post_en", "page_en"}, {"page_en"}])
    monkeypatch.setattr(search_indexer, "missing_public_indexes", probes)
    created = []

    async def setup(missing):
        await search.write_guard.get()()
        created.append(missing)

    monkeypatch.setattr(search_indexer, "setup_content_indexes", setup)
    await search_indexer.ensure_public_indexes(["post_en", "page_en"])
    assert created == [{"page_en"}]
    assert search.write_guard.get() is None


@pytest.fixture
def startup(api, monkeypatch):
    monkeypatch.setattr(
        search_indexer, "list_active_locales", AsyncMock(return_value=[SimpleNamespace(code="en")])
    )
    monkeypatch.setattr(search_indexer, "content_types_in_use", AsyncMock(return_value=["post"]))
    setup = AsyncMock()
    monkeypatch.setattr(search_indexer, "setup_content_indexes", setup)
    return setup


async def search_jobs():
    async with get_session_context() as session:
        return list(await session.scalars(select(SyncJob).where(SyncJob.channel == "search")))


@pytest.mark.asyncio
async def test_concurrent_startup_has_one_writer_and_no_extra_rebuilds(startup):
    entered = asyncio.Event()
    release = asyncio.Event()

    async def configure(names):
        await search.write_guard.get()()
        entered.set()
        await release.wait()

    startup.side_effect = configure
    setup = search_indexer.setup_content_indexes_from_database
    leader = asyncio.create_task(setup())
    try:
        await asyncio.wait_for(entered.wait(), 15)
        assert await asyncio.gather(setup(), setup("post")) == [[], []]
        with pytest.raises(RuntimeError, match="Search writer busy"):
            async with sync_jobs.rebuild_lease(None):
                pytest.fail("manual rebuild must not skip its lease")
        [owner] = await search_jobs()
        assert owner.active_channel == "search" and owner.lease_id
    finally:
        release.set()
        result = await leader
    assert result == ["post_en"]
    startup.assert_awaited_once_with(["post_en"])
    assert not await search_jobs()


@pytest.mark.asyncio
async def test_startup_during_document_update_keeps_one_configuration_job(startup, monkeypatch):
    async with get_session_context() as session:
        key = sync_jobs.enqueue(session, "search", action="index", content_id="one")
        await session.commit()
    owner = await sync_jobs._claim(key)
    setup = search_indexer.setup_content_indexes_from_database
    assert await asyncio.gather(setup(), setup()) == [[], []]
    startup.assert_not_awaited()
    [pending] = [job for job in await search_jobs() if job.id != key]
    assert pending.active_channel is None and pending.lease_id is None
    # A worker from before the upgrade still understands the locale job.
    assert pending.payload == {"action": "locales", "content_type": None, "configure_only": True}
    assert await sync_jobs._claim(pending.id) is None
    assert await sync_jobs._finish(owner, None)
    rebuild = AsyncMock()
    monkeypatch.setattr(search_indexer, "handle_locale_search_reindex", rebuild)
    assert await sync_jobs.process_due("search") == 1
    startup.assert_awaited_once_with(["post_en"])
    rebuild.assert_not_awaited()
    assert not await search_jobs()


@pytest.mark.asyncio
async def test_startup_configuration_error_stays_visible_and_retryable(startup):
    startup.side_effect = RuntimeError("configuration failed")
    with pytest.raises(RuntimeError, match="configuration failed"):
        await search_indexer.setup_content_indexes_from_database("post")
    [pending] = await search_jobs()
    assert pending.last_error == "RuntimeError" and pending.attempts == 1
    assert pending.active_channel is None and pending.lease_id is None
    assert pending.payload["configure_only"] and pending.payload["content_type"] == "post"


@pytest.mark.asyncio
async def test_unrelated_integrity_errors_are_not_writer_conflicts(monkeypatch):
    error = IntegrityError("SQL", {}, Exception("another constraint"))
    session = Mock(scalar=AsyncMock(side_effect=error), rollback=AsyncMock())

    @asynccontextmanager
    async def broken_session():
        yield session

    monkeypatch.setattr(sync_jobs, "_lease_session", broken_session)
    with pytest.raises(IntegrityError, match="another constraint"):
        async with sync_jobs.rebuild_lease(None, configure_only=True):
            pytest.fail("lease unexpectedly acquired")
    with pytest.raises(IntegrityError, match="another constraint"):
        await sync_jobs._claim("one")
