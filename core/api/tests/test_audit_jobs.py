"""Report generation, concurrent readers and the transactional change journal."""
import asyncio

import httpx
import pytest
from sqlalchemy import update

from app.api import site_audit
from app.db.catalog_changes import Watermark, changes_since
from app.db.core_models import Content
from app.db.session import get_session_context
from app.services.audit_report import Inputs, finish
from app.services.site_audit import Audit, Catalog
from tests.test_i18n import create_locale, create_post, create_translation
from tests.test_permissions import as_user, create_role

URL = "/api/site-audit"


def test_sync_reader_when_worker_finishes_during_connection_release(monkeypatch):
    cache = site_audit.Cache()
    completed = []

    async def request_report(*args):
        if len(completed) == 1:
            cache.task = asyncio.create_task(complete())
        return cache

    async def complete():
        completed.append(cache.task)
        cache.task = None

    class Session:
        async def commit(self):
            await cache.task

    async def run():
        monkeypatch.setattr(site_audit, "request_report", request_report)
        cache.task = asyncio.create_task(complete())
        assert await site_audit.report_for(Session(), False, False) is cache
        assert cache.task is None
        assert len(completed) == 2

    asyncio.run(run())


def test_paged_issue_splices_match_full_rebuild_and_preserve_previous_generation():
    inputs = Inputs("", False, {}, [], ())
    first = {f"item-{n:03d}" for n in range(120)}
    changes = {"item-000", "item-039", "item-041", "item-090", "item-120"}
    current = (first - {"item-039"}) | {"item-120"}

    def build(ids, previous=None):
        entries = {
            ("post", uid): {"id": uid, "slug": uid, "title": uid, "status": "published"}
            for uid in ids
        }
        audit = Audit(Catalog(False, "", {"ru", "en"}, entries, set(), set()))
        for key in entries:
            uid = key[1]
            if previous and uid not in changes:
                continue
            n = int(uid[-3:])
            # Changing one group must preserve peer duplicates in another language.
            title = "new" if ids == current and uid in changes else str(n // 3)
            audit.add_title(("en", title), key)
            audit.add_title(("ru", str(n % 13)), key)
            if n % 3 or (ids == current and uid in changes):
                audit.issue(key, "links", "broken_link", "en")
            audit.issue(key, "metadata", "no_description", "ru")
        return finish(inputs, audit, Watermark(1), previous, changes if previous else set())

    prior = build(first)
    original = prior.select(None, "", None, False, 2)
    stable = build(first, prior)
    assert stable.audit.titles is prior.audit.titles
    assert stable.audit.issues is prior.audit.issues
    assert stable.by_source is prior.by_source
    assert stable.select(None, "", None, False, 2) == original
    delta = build(current, stable)
    assert stable.select(None, "", None, False, 2) == original
    full = build(current)
    assert prior.select(None, "", None, False, 2) == original
    assert delta.by_source == full.by_source
    for group in (None, "links", "metadata"):
        for language in (None, "ru", "en"):
            for page in (1, 2, 3, 6, 14):
                args = (group, "", language, False, page)
                assert delta.select(*args) == full.select(*args)


def test_incremental_matches_full_for_titles_missing_targets_and_deletions(api):
    client, admin = api
    create_locale(client, admin, "en", "English", "English", is_default=True)
    create_locale(client, admin)
    source = create_post(
        client,
        admin,
        "source",
        fields={"title": "Same", "body": '<a href="/ru/blog/target">Article</a>'},
    )
    create_post(client, admin, "unrelated")
    create_translation(client, admin, "source", "ru", "published", fields={"title": "Сад"})

    def snapshot():
        response = client.get(URL, headers=admin)
        assert response.status_code == 200, response.text
        return response.json()

    def check(total):
        incremental = snapshot()
        status = client.get(URL + "/status", headers=admin).json()["audit_status"]
        assert (status["state"], status["mode"], status["processed"]) == (
            "ready",
            "incremental",
            total,
        )
        assert incremental == client.get(URL + "?refresh=true", headers=admin).json()
        return incremental["issues"]

    assert any(r["code"] == "broken_link" for r in snapshot()["issues"])
    target = create_post(client, admin, "target", fields={"title": "Same", "body": "test"})
    issues = check(2)
    assert len([i for i in issues if i["code"] == "duplicate_title"]) == 2
    assert not any(i["code"] == "broken_link" for i in issues)
    graph = URL + "/impact/" + target["id"]
    assert client.get(graph, headers=admin).json()["affected"][0]["id"] == source["id"]
    create_translation(client, admin, "target", "ru", "published", fields={"title": "Сад"})
    assert len([i for i in check(1) if i["code"] == "duplicate_title"]) == 4
    assert client.put(
        "/api/content/post/target",
        headers=admin,
        json={
            "fields": {"title": "Changed"},
            "status": "draft",
        },
    ).is_success
    assert any(i["code"] == "draft_link" for i in check(2))
    assert client.delete("/api/content/post/target", headers=admin).is_success
    assert any(i["code"] == "broken_link" for i in check(2))
    assert client.get(graph, headers=admin).status_code == 404


def test_dirty_poll_checks_external_inputs_once_in_the_worker_snapshot(api, monkeypatch):
    client, admin = api
    create_locale(client, admin, "en", "English", "English", is_default=True)
    create_post(client, admin, "initial")
    assert client.get(URL, headers=admin).json()["checked"] == 1
    fingerprint = site_audit.inputs
    sessions = []

    async def record(session):
        sessions.append(session)
        return await fingerprint(session)

    async def poll():
        sessions.clear()
        async with get_session_context() as caller:
            cache = await site_audit.request_report(caller)
            task = cache.task
            assert task is not None
            await caller.commit()
        await task
        assert len(sessions) == 1 and sessions[0] is not caller
        assert cache.status()["state"] == "ready"
        return cache.status()

    monkeypatch.setattr(site_audit, "inputs", record)
    create_post(client, admin, "second")
    status = asyncio.run(poll())
    assert (status["mode"], status["processed"]) == ("incremental", 1)

    # Both the change journal and the active language set changed. The worker
    # must promote the scan to full, including the two unchanged articles.
    create_post(client, admin, "third")
    create_locale(client, admin)
    status = asyncio.run(poll())
    assert (status["mode"], status["processed"]) == ("full", 3)
    result = client.get(URL, headers=admin).json()
    assert result["counts"]["languages"] == 3
    assert result == client.get(URL + "?refresh=true", headers=admin).json()


def test_background_single_flight_failure_and_recovery(api, monkeypatch):
    sync, admin = api
    create_post(sync, admin, "hello")
    _, denied = as_user(
        sync, admin, "reporter", create_role(sync, admin, "no-audit", ["analytics:read"])
    )
    assert sync.get(URL + "/status", headers=denied).status_code == 403
    original = site_audit.scan

    async def run():
        entered, release = asyncio.Event(), asyncio.Event()
        calls = []

        async def controlled(*args):
            calls.append(1)
            entered.set()
            await release.wait()
            return await original(*args)

        monkeypatch.setattr(site_audit, "scan", controlled)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=sync.app), base_url="http://testserver", headers=admin
        ) as client:

            async def settled():
                async with asyncio.timeout(30):
                    while True:
                        status = (await client.get(URL + "/status")).json()["audit_status"]
                        if status["state"] != "running":
                            return status
                        await asyncio.sleep(0.03)

            start = await client.get(URL + "?background=true")
            assert start.status_code == 202 and start.json()["audit_status"]["state"] == "running"
            await asyncio.wait_for(entered.wait(), 10)
            # Readers return without waiting and repeated refreshes join the same scan.
            responses = await asyncio.gather(
                *(client.get(URL + "?background=true&refresh=true") for _ in range(4))
            )
            assert all(r.status_code == 202 for r in responses)
            assert len(calls) == 1
            release.set()
            first = await settled()
            assert first["state"] == "ready" and first["processed"] == 1
            release.clear()
            refreshing = await client.get(URL + "?background=true&refresh=true")
            assert refreshing.json()["audit_status"]["generation"] == first["generation"]
            assert refreshing.json()["checked"] == 1
            assert refreshing.json()["audit_status"]["state"] == "running"
            release.set()
            second = await settled()
            assert second["generation"] != first["generation"]

            async def failure(*args):
                raise RuntimeError("private details")

            monkeypatch.setattr(site_audit, "scan", failure)
            await client.get(URL + "?background=true&refresh=true")
            failed = await settled()
            assert failed["state"] == "failed" and failed["generation"] == second["generation"]
            result = await client.get(URL + "?background=true")
            assert result.json()["checked"] == 1 and "private details" not in result.text
            assert (await client.get(URL)).status_code == 503
            monkeypatch.setattr(site_audit, "scan", original)
            await client.get(URL + "?background=true&refresh=true")
            assert (await settled())["state"] == "ready"

    asyncio.run(run())


def test_concurrent_transactions_do_not_skip_or_replay_changes(api):
    client, admin = api
    a, b = (create_post(client, admin, s)["id"] for s in ("one", "two"))

    async def run():
        async with get_session_context() as writer, get_session_context() as other:
            if writer.get_bind().dialect.name != "postgresql":
                pytest.skip("PostgreSQL snapshot visibility")
            initial, _ = await changes_since(other, None)
            await writer.execute(update(Content).where(Content.id == a).values(version=3))
            await other.execute(update(Content).where(Content.id == b).values(version=2))
            await other.commit()
            mark, keys = await changes_since(other, initial)
            assert keys == {b}
            assert (await changes_since(other, mark))[1] == set()
            await writer.commit()
            final, keys = await changes_since(other, mark)
            assert keys == {a}
            assert (await changes_since(other, final))[1] == set()
            await writer.execute(update(Content).where(Content.id == a).values(version=4))
            await writer.rollback()
            assert (await changes_since(other, final))[1] == set()

    asyncio.run(run())


def test_incremental_reuses_unchanged_indexes_and_bounds_bulk_invalidations(api, monkeypatch):
    client, admin = api
    create_post(client, admin, fields={"title": "Demo", "body": '<a href="/gone">Link</a>'})
    monkeypatch.setattr(site_audit, "MAX_INCREMENT", 2)
    original = site_audit.changes_since
    reads = []
    reports = []
    scan = site_audit.scan

    async def track(*args, **kwargs):
        mark, changed = await original(*args, **kwargs)
        reads.append(len(changed))
        return mark, changed

    async def remember(*args, **kwargs):
        report = await scan(*args, **kwargs)
        reports.append(report)
        return report

    monkeypatch.setattr(site_audit, "changes_since", track)
    monkeypatch.setattr(site_audit, "scan", remember)
    assert client.get(URL, headers=admin).json()["checked"] == 1
    initial = reports[-1].audit
    assert initial.missing[("page", "gone")] == {("post", "hello")}
    assert client.put(
        "/api/content/post/hello",
        headers=admin,
        json={"fields": {"title": "Demo", "body": '<a href="/elsewhere">Link</a>'}},
    ).is_success
    assert client.get(URL, headers=admin).json()["checked"] == 1
    updated = reports[-1].audit
    assert updated.catalog.media is initial.catalog.media
    assert updated.catalog.forms is initial.catalog.forms
    assert set(updated.missing) == {("page", "elsewhere")}
    assert set(initial.missing) == {("page", "gone")}
    assert updated.missing_by_source[("post", "hello")] == {("page", "elsewhere")}
    for slug in ("first", "second", "third", "fourth"):
        create_post(client, admin, slug)
    reads.clear()
    result = client.get(URL, headers=admin).json()
    assert result["checked"] == 5
    assert max(reads) == 3  # Limit plus one signals the full rebuild.
    assert reports[-1].audit.catalog.media is not updated.catalog.media
    assert result == client.get(URL + "?refresh=true", headers=admin).json()
