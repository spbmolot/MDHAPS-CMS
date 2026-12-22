"""Recovery across transactions, retries, and simultaneous workers."""

import asyncio
from datetime import timedelta
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select, update

from app.api import health
from app.config import get_settings
from app.core import search
from app.core.datetimes import utc_now
from app.db.models.sync_job import SyncJob
from app.db.session import get_session_context
from app.services import search_indexer, sync_jobs

OPERATIONS = "/api/health/operations"


def configure_theme(monkeypatch):
    monkeypatch.setattr(get_settings(), "theme_revalidate_url", "https://theme.invalid/api/revalidate")
    monkeypatch.setattr(get_settings(), "revalidate_secret", "testing")


async def queue():
    async with get_session_context() as session:
        return list(await session.scalars(select(SyncJob)))


def test_crash_between_commit_and_background_tasks(api, monkeypatch):
    client, headers = api
    configure_theme(monkeypatch)
    calls = []

    async def interrupted(*ids):
        pass

    async def index(content_id):
        calls.append(content_id)

    async def accepted(self, url, **kwargs):
        calls.extend(kwargs["json"]["value"])
        return httpx.Response(200)

    monkeypatch.setattr("app.services.events.deliver_background", interrupted)
    monkeypatch.setattr(search_indexer, "index_content_in_search_indexes", index)
    monkeypatch.setattr(httpx.AsyncClient, "put", accepted)
    result = client.post("/api/content/post", headers=headers,
                         json={"slug": "crash", "fields": {"title": "Hello", "body": "Body"}})
    assert result.status_code == 201
    assert not calls and len(asyncio.run(queue())) == 2
    asyncio.run(sync_jobs.process_due("theme"))
    asyncio.run(sync_jobs.process_due("search"))
    assert calls == ["content-post-crash", "content-post", "content", result.json()["id"]]
    assert not asyncio.run(queue())


def test_rollback_and_expired_leases(api, monkeypatch):
    async def run():
        async with get_session_context() as session:
            sync_jobs.enqueue(session, "search", action="locales")
            await session.flush()
            await session.rollback()
        assert not await queue()
        async with get_session_context() as session:
            one = sync_jobs.enqueue(session, "search", action="locales")
            two = sync_jobs.enqueue(session, "search", action="locales")
            await session.commit()
        winners = await asyncio.gather(*(sync_jobs._claim(one) for _ in range(2)))
        assert sum(job is not None for job in winners) == 1
        original = next(job for job in winners if job)
        assert await sync_jobs._claim(two) is None
        async with get_session_context() as session:
            await session.execute(update(SyncJob).where(SyncJob.id == one)
                                  .values(due_at=utc_now() - timedelta(seconds=1)))
            await session.commit()
        replacement = await sync_jobs._claim(one)
        assert original.lease_id != replacement.lease_id
        await sync_jobs._finish(original, None)
        assert len(await queue()) == 2
        await sync_jobs._finish(replacement, None)
        assert await sync_jobs._claim(two) is not None

    asyncio.run(run())


def test_missing_index_is_success_only_for_deletion():
    result = SimpleNamespace(status="failed", error={"code": "index_not_found"})
    client = SimpleNamespace(wait_for_task=lambda uid, timeout: result)
    task = SimpleNamespace(task_uid=8)
    asyncio.run(search._confirm(client, task, "deletion"))
    with pytest.raises(RuntimeError):
        asyncio.run(search._confirm(client, task, "indexing"))
    result.error = {"code": "internal"}
    with pytest.raises(RuntimeError):
        asyncio.run(search._confirm(client, task, "deletion"))


def test_delayed_meili_failure_retries_and_acknowledges_only_success(api, monkeypatch):
    statuses = ["failed", "succeeded"]
    received = []

    def wait(uid, timeout):
        received.append(uid)
        return SimpleNamespace(status=statuses.pop(0), error="sensitive provider detail")

    fake = SimpleNamespace(wait_for_task=wait)
    index = SimpleNamespace(add_documents=lambda docs, primary_key: SimpleNamespace(task_uid=123))

    async def ignore(name):
        pass

    async def write(content_id):
        await search.index_content_batch([{"id": content_id}], "post_en", strict=True)

    monkeypatch.setattr(search_indexer, "index_content_in_search_indexes", write)
    monkeypatch.setattr(search, "get_content_index", lambda _: index)
    monkeypatch.setattr(search, "get_meilisearch", lambda: fake)
    monkeypatch.setattr(search, "setup_content_index", ignore)

    async def run():
        async with get_session_context() as session:
            sync_jobs.enqueue(session, "search", action="index", content_id="123")
            await session.commit()
        assert await sync_jobs.process_due("search") == 1
        [job] = await queue()
        assert job.last_error == "RuntimeError" and job.attempts == 1
        assert job.lease_id is None and job.active_channel is None
        assert await sync_jobs.process_due("search") == 0
        async with get_session_context() as session:
            await sync_jobs.retry_failed(session)
            await session.commit()
        assert await sync_jobs.process_due("search") == 1
        assert not await queue()
        assert received == [123, 123]

    asyncio.run(run())


@pytest.mark.parametrize("partial", [False, True])
def test_manual_revalidation_reports_partial_or_full_failure_and_recovers(api, monkeypatch, partial):
    client, headers = api
    configure_theme(monkeypatch)
    recovered = False
    seen = []

    async def unsupported(self, url, **kwargs):
        return httpx.Response(405)

    async def post(self, url, **kwargs):
        tag = kwargs["params"]["value"]
        seen.append(tag)
        return httpx.Response(200 if recovered or partial and tag == "content" else 503)

    monkeypatch.setattr(httpx.AsyncClient, "put", unsupported)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    payload = {"content_type": "post", "slug": "example"}
    res = client.post("/api/revalidate/content", json=payload, headers=headers)
    assert res.status_code == 502
    assert res.json()["detail"] == {
        "revalidated": ["content"] if partial else [],
        "failed": ["content-post-example", "content-post"] + ([] if partial else ["content"]),
        "queued": True,
    }
    [job] = asyncio.run(queue())
    assert job.channel == "theme" and job.last_error == "ThemeRejected"
    recovered = True
    assert client.post(OPERATIONS + "/retry", headers=headers).json() == {"scheduled": 1}
    assert asyncio.run(sync_jobs.process_due("theme")) == 1
    assert not asyncio.run(queue())
    assert seen == ["content-post-example", "content-post", "content"] * 2
    assert client.post("/api/revalidate/content", json=payload, headers=headers).json() == {
        "revalidated": seen[:3], "failed": [],
    }


def test_monitoring_requires_permissions_and_exposes_no_job_payload(api, monkeypatch, tmp_path):
    client, headers = api

    async def available(*args):
        return True

    monkeypatch.setattr(health, "probe_meilisearch", available)
    monkeypatch.setattr(health, "probe_redis", available)
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    assert client.get(OPERATIONS).status_code == 401
    assert client.post(OPERATIONS + "/reindex").status_code == 401
    assert client.post(OPERATIONS + "/retry").status_code == 401
    assert client.get(OPERATIONS, headers=headers).json()["last_backup_at"] is None
    (tmp_path / ".last-backup.json").write_text('{"completed_at":"2026-01-02T10:20:30+00:00"}')
    assert client.post(OPERATIONS + "/reindex", headers=headers).status_code == 202
    data = client.get(OPERATIONS, headers=headers).json()
    assert data["last_backup_at"].startswith("2026-01-02T10:20:30")
    assert data["meilisearch"] and data["redis"]
    assert data["jobs"]["search"]["pending"] == 1
    assert "payload" not in str(data)
    assert data["scheduler_lag_seconds"] == 0
