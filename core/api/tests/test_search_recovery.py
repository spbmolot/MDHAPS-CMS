"""Search writer races without sleeps or edits to queue rows."""

import asyncio
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.core import search
from app.core.datetimes import normalize_datetime_to_utc
from app.db.models.sync_job import SyncJob
from app.db.session import get_session_context
from app.services import search_indexer, sync_jobs


@pytest.mark.parametrize("uncertain", ["swap", "rollback"])
def test_unknown_swap_outcome_keeps_generation_until_verified_replacement(monkeypatch, uncertain):
    names = {"post_en", "page_en"}
    retained = set()

    async def ready():
        return True

    async def configure(indexes):
        names.update(indexes)

    async def confirm(client, task, operation):
        if not retained and operation == uncertain:
            raise TimeoutError

    async def verify(client, expected):
        assert retained <= names
        if not retained and uncertain == "rollback" and "post_en" in expected:
            raise RuntimeError("failed check")

    client = SimpleNamespace(
        get_indexes=lambda params: {"results": [SimpleNamespace(uid=name) for name in names], "total": len(names)},
        swap_indexes=lambda pairs: object(),
        delete_index=names.remove,
    )
    monkeypatch.setattr(search, "ensure_meilisearch", ready)
    monkeypatch.setattr(search, "_configured_content_indexes", set())
    monkeypatch.setattr(search, "get_meilisearch", lambda: client)
    monkeypatch.setattr(search, "setup_content_indexes", configure)
    monkeypatch.setattr(search, "_verify_indexes", verify)
    monkeypatch.setattr(search, "_confirm", confirm)

    async def run():
        token = search.write_guard.set(ready)
        checks = {"post_en": search.IndexCheck(), "page_en": search.IndexCheck()}
        try:
            with pytest.raises(TimeoutError):
                async with search.staged_indexes(checks, full=True) as staged:
                    first = set(staged.values())
            retained.update(first)
            assert retained <= names
            with pytest.raises(RuntimeError, match="failed build"):
                async with search.staged_indexes(checks, full=True):
                    raise RuntimeError("failed build")
            assert retained <= names
            async with search.staged_indexes({"page_en": search.IndexCheck()}, full=False):
                pass
            assert retained <= names
            async with search.staged_indexes(checks, full=True):
                assert retained <= names
            assert names == {"post_en", "page_en"}
        finally:
            search.write_guard.reset(token)

    asyncio.run(run())


async def pending():
    async with get_session_context() as session:
        return list(await session.scalars(select(SyncJob)))


async def schedule(count):
    async with get_session_context() as session:
        ids = [
            sync_jobs.enqueue(session, "search", action="index", content_id=str(number), content_type="post")
            for number in range(count)
        ]
        await session.commit()
        return ids


def advance_clock(monkeypatch):
    later = sync_jobs.utc_now() + timedelta(seconds=max(5, get_settings().sync_lease_seconds) + 1)
    monkeypatch.setattr(sync_jobs, "utc_now", lambda: later)


def test_cancelled_writer_leaves_recoverable_lease(api, monkeypatch):
    started = asyncio.Event()
    completed = []

    async def interrupted(item):
        started.set()
        await asyncio.Event().wait()

    async def recovered(item):
        completed.append(item)

    async def run():
        await schedule(1)
        monkeypatch.setattr(search_indexer, "index_content_in_search_indexes", interrupted)
        worker = asyncio.create_task(sync_jobs.process_due("search"))
        await asyncio.wait_for(started.wait(), 5)
        worker.cancel()
        with pytest.raises(asyncio.CancelledError):
            await worker
        [claimed] = await pending()
        assert claimed.lease_id and await sync_jobs.process_due("search") == 0
        with pytest.raises(RuntimeError, match="busy"):
            await search_indexer.reindex()
        advance_clock(monkeypatch)
        assert not await sync_jobs._finish(claimed, None)
        assert not await sync_jobs._finish(claimed, "Expired")
        monkeypatch.setattr(search_indexer, "index_content_in_search_indexes", recovered)
        assert await sync_jobs.process_due("search") == 1
        assert completed == ["0"]
        [settlement] = await pending()
        assert settlement.id == claimed.id and settlement.lease_id is None
        assert await sync_jobs.process_due("search") == 0
        advance_clock(monkeypatch)
        assert await sync_jobs.process_due("search") == 1 and not await pending()

    asyncio.run(run())


def test_killed_writer_late_batch_reconciles_once_after_repeated_takeover(api, monkeypatch):
    live = {}
    database = {"0": "new", "1": None, "2": "published"}
    calls = []

    async def write(items):
        calls.append(items)
        for item in items:
            if database[item] is None:
                live.pop(item, None)
            else:
                live[item] = database[item]

    async def run():
        monkeypatch.setattr(search_indexer, "index_content_group", write)
        [first, *_] = await schedule(3)
        dead = await sync_jobs._claim(first)
        assert len(await sync_jobs._followers(dead, 99)) == 2
        # Both writers die after admission without ever calling _complete.
        advance_clock(monkeypatch)
        second = await sync_jobs._claim(first)
        assert len(await sync_jobs._followers(second, 99)) == 2
        advance_clock(monkeypatch)
        assert await sync_jobs.process_due("search") == 3
        assert live == {"0": "new", "2": "published"}
        [row] = await pending()
        assert row.id == first and row.payload["items"] == dict.fromkeys(database, "post")
        assert normalize_datetime_to_utc(row.due_at) > sync_jobs.utc_now()
        # A proxy now forwards a stale batch including a deleted document.
        live.update(dict.fromkeys(database, "old"))
        assert await sync_jobs.process_due("search") == 0
        database["2"] = "newest"
        advance_clock(monkeypatch)
        # Even a crash while processing the verification cannot start a chain.
        assert await sync_jobs._claim(first)
        advance_clock(monkeypatch)
        assert await sync_jobs.process_due("search") == 1
        assert len(calls) == 2 and live == {"0": "new", "2": "newest"}
        assert not await pending()

    asyncio.run(run())


def test_expired_writer_cannot_submit_even_before_takeover(api, monkeypatch):
    submitted = []

    async def run():
        [job_id] = await schedule(1)
        job = await sync_jobs._claim(job_id)
        async with sync_jobs._running(job):
            advance_clock(monkeypatch)
            with pytest.raises(sync_jobs.LeaseLost):
                await search._submit(submitted.append, "stale")
        assert not submitted
        assert await sync_jobs._claim(job_id)

    asyncio.run(run())


def test_full_batch_drains_once_and_keeps_concurrent_edit(api, monkeypatch):
    groups = []

    async def write(items):
        groups.append(set(items))
        if len(groups) == 1:
            # A later transaction edits a row while its batch is in flight.
            async with get_session_context() as session:
                sync_jobs.enqueue(session, "search", action="index", content_id=min(items), content_type="post")
                await session.commit()
            assert await sync_jobs.process_due("search") == 0

    async def run():
        monkeypatch.setattr(search_indexer, "index_content_group", write)
        await schedule(101)
        assert await sync_jobs.process_due("search") == 100
        assert len(await pending()) == 2
        assert await sync_jobs.process_due("search") == 2
        assert len(groups[0]) == 100 and min(groups[0]) in groups[1]
        assert groups[0] | groups[1] == {str(i) for i in range(101)}
        assert not await pending()

    asyncio.run(run())


def test_failed_group_retries_individually_without_starving_valid_rows(api, monkeypatch):
    recorded = []

    async def rejected(items):
        raise RuntimeError("provider detail")

    async def single(item):
        if item == "1":
            raise RuntimeError("invalid document")
        recorded.append(item)

    async def run():
        monkeypatch.setattr(search_indexer, "index_content_group", rejected)
        monkeypatch.setattr(search_indexer, "index_content_in_search_indexes", single)
        await schedule(3)
        assert await sync_jobs.process_due("search") == 3
        rows = await pending()
        assert len(rows) == 3 and all(row.last_error == "RuntimeError" for row in rows)
        async with get_session_context() as session:
            assert await sync_jobs.retry_failed(session) == 3
            await session.commit()
        assert await sync_jobs.process_due("search") == 3
        [failed] = await pending()
        assert failed.payload["content_id"] == "1" and failed.attempts == 2
        assert sorted(recorded) == ["0", "2"]

    asyncio.run(run())
