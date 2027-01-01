"""Recovery across transactions, retries, and simultaneous workers."""

import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select, update

from app.api import health
from app.config import get_settings
from app.core import revalidation, search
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


def test_unchanged_draft_address_keeps_public_cache_and_pending_withdrawal(api, monkeypatch):
    client, headers = api
    configure_theme(monkeypatch)

    async def hold(*ids):
        pass

    monkeypatch.setattr("app.services.events.deliver_background", hold)
    url = "/api/content/post"
    fields = {"title": "Article", "body": "Before"}
    created = client.post(url, headers=headers, json={
        "slug": "private-edit", "fields": fields, "status": "published",
    })
    assert created.status_code == 201
    path = url + "/private-edit"
    withdrawn = client.post(path + "/unpublish", headers=headers)
    assert withdrawn.status_code == 200

    def pending(channel):
        return {job.id for job in asyncio.run(queue()) if job.channel == channel}

    theme_before, search_before = pending("theme"), pending("search")
    assert len(theme_before) == len(search_before) == 2
    saved = client.put(path, headers=headers, json={
        "expected_version": withdrawn.json()["version"], "fields": {**fields, "body": "Private"},
    })
    assert saved.status_code == 200 and saved.json()["status"] == "draft"
    assert pending("theme") == theme_before
    assert len(pending("search") - search_before) == 1
    assert client.get(path).status_code == 404

    changed = client.put(path, headers=headers, json={
        "expected_version": saved.json()["version"], "slug": "renamed-draft",
    })
    assert changed.status_code == 200
    renamed = pending("theme")
    assert len(renamed - theme_before) == 1
    assert client.post(url + "/renamed-draft/publish", headers=headers).status_code == 200
    assert len(pending("theme") - renamed) == 1


def test_disabled_search_never_contacts_provider_or_queues_work(api, monkeypatch):
    client, headers = api
    monkeypatch.setattr(get_settings(), "search_enabled", False)

    def unexpected(*args, **kwargs):
        pytest.fail("disabled search must not connect")

    monkeypatch.setattr(search, "Client", unexpected)
    monkeypatch.setattr(httpx.AsyncClient, "get", unexpected)
    with pytest.raises(RuntimeError, match="SEARCH_ENABLED=false"):
        asyncio.run(search.init_meilisearch(get_settings()))
    assert client.get("/api/health").json()["meilisearch"] == "disabled"
    ready = client.get("/api/health/ready")
    assert ready.status_code == 200 and ready.json()["search_enabled"] is False
    assert client.get("/api/search?q=test").status_code == 503
    assert client.get("/api/search/suggest?q=test").status_code == 503
    assert client.post(OPERATIONS + "/reindex", headers=headers).status_code == 503
    locales = "/api/i18n/locales"
    language = {"code": "it", "name": "Italian", "native_name": "Italiano"}
    assert client.post(locales, headers=headers, json=language).status_code == 201
    assert client.put(locales + "/it", headers=headers, json={"is_active": False}).is_success
    assert client.delete(locales + "/it", headers=headers).is_success
    entry = {"slug": "example", "fields": {"title": "Hello", "body": "Body"}}
    assert client.post("/api/content/post", headers=headers, json=entry).status_code == 201
    assert client.delete("/api/content/post/example", headers=headers).is_success
    summary = client.get(OPERATIONS, headers=headers).json()
    assert summary["search_enabled"] is False
    assert summary["jobs"]["search"]["enabled"] is False
    assert summary["jobs"]["search"]["pending"] == 0
    assert not asyncio.run(queue())


def test_disabling_channels_pauses_their_existing_jobs_without_losing_them(api, monkeypatch):
    configure_theme(monkeypatch)
    settings = get_settings()
    calls = []

    async def dispatch(job, followers):
        calls.append(job.channel)

    monkeypatch.setattr(sync_jobs, "_dispatch", dispatch)

    async def run():
        async with get_session_context() as session:
            jobs = sync_jobs.enqueue_content(session, {"id": "1", "content_type_id": "post", "slug": "test"})
            assert len(jobs) == 2
            await session.flush()
            await session.execute(update(SyncJob).values(last_error="RuntimeError"))
            await session.commit()
        monkeypatch.setattr(settings, "search_enabled", False)
        monkeypatch.setattr(settings, "theme_revalidate_url", "")
        async with get_session_context() as session:
            assert await sync_jobs.retry_failed(session) == 0
        with pytest.raises(RuntimeError, match="SEARCH_ENABLED=false"):
            async with sync_jobs.rebuild_lease(None):
                pytest.fail("rebuild lease acquired")
        await sync_jobs.deliver_background(*jobs)
        assert await sync_jobs.process_due("search") == 0
        assert await sync_jobs.process_due("theme") == 0
        assert not calls and len(await queue()) == 2
        monkeypatch.setattr(settings, "search_enabled", True)
        assert await sync_jobs.process_due("search") == 1
        assert calls == ["search"]
        assert await sync_jobs.process_due("theme") == 0
        configure_theme(monkeypatch)
        assert await sync_jobs.process_due("theme") == 1
        assert calls == ["search", "theme"]
        assert not await queue()

    asyncio.run(run())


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


def test_external_worker_keeps_job_until_consumer_runs(api, monkeypatch):
    client, headers = api
    configure_theme(monkeypatch)
    monkeypatch.setattr(get_settings(), "sync_external_worker", True)
    monkeypatch.setattr(get_settings(), "search_enabled", False)
    calls = []

    async def accepted(self, url, **kwargs):
        calls.append(url)
        return httpx.Response(200)

    monkeypatch.setattr(httpx.AsyncClient, "put", accepted)
    response = client.post(
        "/api/content/post", headers=headers,
        json={"slug": "worker-test", "fields": {"title": "Worker", "body": "Body"}},
    )
    assert response.status_code == 201
    assert not calls and len(asyncio.run(queue())) == 1
    assert asyncio.run(sync_jobs.process_due("theme")) == 1
    assert calls and not asyncio.run(queue())


def test_external_worker_requires_explicit_configuration(monkeypatch):
    from scripts.sync_worker import run

    monkeypatch.setattr(get_settings(), "sync_external_worker", False)
    with pytest.raises(SystemExit, match="SYNC_EXTERNAL_WORKER"):
        asyncio.run(run())


def test_worker_standalone_registers_all_relationships():
    """API tests import additional models that can hide a broken worker entry point."""
    import subprocess
    import sys
    from pathlib import Path

    subprocess.run(
        [sys.executable, "-c",
         "import scripts.sync_worker; from sqlalchemy.orm import configure_mappers; configure_mappers()"],
        cwd=Path(__file__).resolve().parents[1], check=True, timeout=60,
    )


def test_theme_worker_reuses_its_connections_without_reusing_cookies(monkeypatch):
    configure_theme(monkeypatch)
    settings = get_settings()
    clients = []
    sent = []

    def handler(request):
        sent.append((request.url.host, request.headers["x-revalidate-secret"], request.headers.get("cookie")))
        return httpx.Response(200, headers={"set-cookie": "unexpected=value; Path=/; Secure"})

    async def create(secret):
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler), headers={"x-revalidate-secret": secret})
        clients.append(client)
        return client

    async def process(channel, limit):
        assert channel == "theme" and limit == sync_jobs.SEARCH_BATCH_SIZE
        assert await revalidation.revalidate_tag("content")
        await asyncio.gather(*(revalidation.revalidate_content("post", str(i)) for i in range(4)))
        assert len(clients) == 1 and not clients[0].is_closed
        monkeypatch.setattr(settings, "revalidate_secret", "rotated")
        assert await revalidation.revalidate_all()
        monkeypatch.setattr(settings, "theme_revalidate_url", "https://other.invalid/api/revalidate")
        assert await revalidation.revalidate_tag("content")
        raise asyncio.CancelledError

    monkeypatch.setattr(revalidation, "_client", create)
    monkeypatch.setattr(sync_jobs, "process_due", process)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(asyncio.wait_for(sync_jobs.worker("theme"), timeout=4))
    assert len(clients) == 3 and all(client.is_closed for client in clients)
    assert sent == [("theme.invalid", "testing", None)] * 5 + [
        ("theme.invalid", "rotated", None), ("other.invalid", "rotated", None)
    ]


def test_search_worker_expands_only_the_queue_window(monkeypatch):
    requested = []

    async def process(channel, limit):
        requested.append((channel, limit))
        raise asyncio.CancelledError

    monkeypatch.setattr(sync_jobs, "process_due", process)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(sync_jobs.worker("search"))
    assert requested == [("search", sync_jobs.SEARCH_QUEUE_WINDOW)]
    assert sync_jobs.SEARCH_QUEUE_WINDOW > sync_jobs.SEARCH_BATCH_SIZE == 100


def test_theme_pool_setup_error_keeps_per_job_retries(monkeypatch):
    configure_theme(monkeypatch)
    attempts = []

    async def create(secret):
        attempts.append(secret)
        if len(attempts) == 1:
            raise OSError
        return httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(503)))

    async def run():
        async with revalidation.worker_client():
            assert not await revalidation.revalidate_tag("content")

    monkeypatch.setattr(revalidation, "_client", create)
    asyncio.run(run())
    assert attempts == ["testing", "testing"]


def test_revalidation_does_not_mix_configuration_snapshots(monkeypatch):
    configure_theme(monkeypatch)
    settings = get_settings()
    checked = []

    @asynccontextmanager
    async def connection(url, secret):
        # Emulate a settings reload during connection setup. No HTTP requests.
        monkeypatch.setattr(settings, "theme_revalidate_url", "https://theme.invalid/updated")
        yield url

    async def record(opened_for, destination, kind, value):
        checked.append((opened_for, destination))
        return True

    monkeypatch.setattr(revalidation, "_connection", connection)
    monkeypatch.setattr(revalidation, "_post", record)
    assert asyncio.run(revalidation.revalidate_all())
    assert asyncio.run(revalidation.revalidate_all())
    assert len(checked) == 2 and checked[0] != checked[1]
    assert all(opened_for == destination for opened_for, destination in checked)
