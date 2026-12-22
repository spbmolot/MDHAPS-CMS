"""Search against a real Meilisearch.

Runs when MEILISEARCH_TEST_URL points to a Meilisearch whose data may be
wiped (CI starts one; locally: meilisearch --master-key <key> and
MEILISEARCH_TEST_KEY=<key>). Skipped otherwise.
"""

import asyncio
import os
import threading
import time
from datetime import timedelta
from uuid import uuid4

import pytest
from meilisearch.index import Index

import app.core.search as search
from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.session import get_session_context
from app.services import search_indexer, sync_jobs

MEILI_URL = os.environ.get("MEILISEARCH_TEST_URL")
pytestmark = pytest.mark.skipif(not MEILI_URL, reason="MEILISEARCH_TEST_URL is not set")

# Match app.core.search while seeding fixtures on a busy integration host.
INDEX_WAIT_MS = 60_000
TEST_INDEXES = ("post_en", "post_ru", "page_en", "page_ru", "content")


@pytest.fixture
def meili(api, monkeypatch):
    """The API as it runs when Meilisearch was down at startup: not connected yet."""
    settings = get_settings().model_copy(
        update={"meilisearch_url": MEILI_URL, "meilisearch_master_key": os.environ.get("MEILISEARCH_TEST_KEY")}
    )
    monkeypatch.setattr(search, "_meili_client", None)
    monkeypatch.setattr(search, "_settings", settings)
    monkeypatch.setattr(search, "_next_attempt", 0.0)
    asyncio.run(search.init_meilisearch(settings))
    client = search.get_meilisearch()
    for uid in TEST_INDEXES:
        try:
            client.wait_for_task(client.index(uid).delete_all_documents().task_uid, INDEX_WAIT_MS)
        except Exception:
            pass
    search._meili_client = None  # the first request connects
    search._next_attempt = 0.0
    return api


def wait_for_indexing():
    client = search.get_meilisearch()
    for task in client.get_tasks({"statuses": ["enqueued", "processing"]}).results:
        client.wait_for_task(task.uid, INDEX_WAIT_MS)


def create_locale(client, headers, code, name, native_name, is_default=False):
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={
            "code": code,
            "name": name,
            "native_name": native_name,
            "is_default": is_default,
        },
    )
    assert response.status_code == 201, response.text


def create(client, headers, slug, status, title, body):
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={"content_type_id": "post", "slug": slug, "status": status,
              "fields": {"title": title, "body": body}},
    )
    assert response.status_code == 201


def find(client, query, headers=None, locale=None):
    deadline = time.monotonic() + 10
    params = {"q": query}
    if locale:
        params["locale"] = locale
    while True:
        response = client.get("/api/search", params=params, headers=headers or {})
        if response.status_code == 200 or time.monotonic() > deadline:
            return response
        time.sleep(0.2)


def test_published_content_is_found_in_its_own_locale_only(meili):
    client, headers = meili
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers, "ru", "Russian", "Русский")

    # connects on the first use, without an API restart
    assert client.get("/api/search", params={"q": "anything"}).status_code == 200

    create(client, headers, "zebras", "published", "Striped zebras", "<p>Zebras live in <b>herds</b>.</p>")
    create(client, headers, "secret", "draft", "Secret zebras", "<p>Not yet.</p>")
    wait_for_indexing()

    hits = find(client, "zebras").json()["hits"]
    assert [hit["slug"] for hit in hits] == ["zebras"]
    assert "<mark>" in hits[0]["_formatted"]["title"]

    # no cross-locale fallback: the English original is not searched through ru
    assert find(client, "zebras", locale="ru").json()["hits"] == []

    translated = client.post(
        "/api/i18n/content/post/zebras/translations",
        headers=headers,
        json={
            "locale_code": "ru",
            "fields": {"title": "Полосатые зебры", "body": "<p>Зебры живут табунами.</p>"},
            "status": "published",
        },
    )
    assert translated.status_code == 201, translated.text
    wait_for_indexing()

    russian_hits = find(client, "зебры", locale="ru").json()["hits"]
    assert [hit["slug"] for hit in russian_hits] == ["zebras"]
    assert russian_hits[0]["title"] == "Полосатые зебры"
    assert find(client, "Полосатые").json()["hits"] == []

    # rich text is indexed as text: a word right after a tag is found
    assert [hit["slug"] for hit in find(client, "herds").json()["hits"]] == ["zebras"]

    # editors see drafts
    slugs = {hit["slug"] for hit in find(client, "zebras", headers).json()["hits"]}
    assert slugs == {"zebras", "secret"}

    # unpublished content disappears from public search in every locale
    assert client.post("/api/content/post/zebras/unpublish", headers=headers).status_code == 200
    wait_for_indexing()
    assert find(client, "zebras").json()["hits"] == []
    assert find(client, "зебры", locale="ru").json()["hits"] == []


def test_unreachable_meilisearch_answers_503(api, monkeypatch):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    settings = get_settings().model_copy(update={"meilisearch_url": "http://127.0.0.1:9"})
    monkeypatch.setattr(search, "_meili_client", None)
    monkeypatch.setattr(search, "_settings", settings)
    monkeypatch.setattr(search, "_next_attempt", 0.0)

    assert client.get("/api/search", params={"q": "x"}).status_code == 503
    # the next attempt waits: requests do not each wait for a connection timeout
    assert search._next_attempt > time.monotonic()


def test_public_results_fail_closed_until_durable_recovery(meili, monkeypatch):
    """An idle, reachable Meili can still hold yesterday's published document."""
    client, headers = meili
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers, "ru", "Russian", "Русский")
    create(client, headers, "daybreak", "published", "Daybreak", "Sunrise")
    translation = "/api/i18n/content/post/daybreak/translations"
    assert client.post(translation, headers=headers, json={
        "locale_code": "ru", "fields": {"title": "Рассвет"}, "status": "published",
    }).status_code == 201
    wait_for_indexing()
    assert len(find(client, "daybreak").json()["hits"]) == 1
    assert len(find(client, "Рассвет", locale="ru").json()["hits"]) == 1

    async def retry():
        async with get_session_context() as session:
            assert await sync_jobs.retry_failed(session) >= 1
            await session.commit()
        assert await sync_jobs.process_due("search") >= 1

    def disconnect():
        monkeypatch.setattr(search, "_meili_client", None)
        monkeypatch.setattr(search, "_next_attempt", time.monotonic() + 30)

    def stale(query, locale):
        search._next_attempt = 0
        response = find(client, query, locale=locale)
        assert response.status_code == 200 and response.json()["hits"] == []
        assert response.json()["total"] == 0
        assert client.get("/api/search/suggest", params={"q": query, "locale": locale}).json() == []
        # The direct index still contains the old public document.
        index = search.get_meilisearch().index("post_" + locale)
        assert index.search(query)["hits"][0]["status"] == "published"
        asyncio.run(retry())
        return index

    disconnect()
    assert client.put(translation + "/ru", headers=headers, json={"status": "draft"}).status_code == 200
    assert not stale("Рассвет", "ru").search("Рассвет")["hits"]
    disconnect()
    assert client.post("/api/content/post/daybreak/unpublish", headers=headers).status_code == 200
    assert client.get("/api/content/post/daybreak").status_code == 404
    assert stale("daybreak", "en").search("daybreak")["hits"][0]["status"] == "draft"
    assert client.post("/api/content/post/daybreak/publish", headers=headers).status_code == 200
    disconnect()
    assert client.put("/api/content/post/daybreak", headers=headers, json={"slug": "morning"}).status_code == 200
    assert stale("daybreak", "en").search("daybreak")["hits"][0]["slug"] == "morning"
    disconnect()
    assert client.delete("/api/content/post/morning", headers=headers).status_code == 204
    assert not stale("daybreak", "en").search("daybreak")["hits"]


def test_rebuild_interruption_retains_live_index_then_reclaims_stranded_stage(meili, monkeypatch):
    client, headers = meili
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create(client, headers, "zebra", "published", "Zebra", "Plains")
    create(client, headers, "panda", "published", "Panda", "Bamboo")
    backend = search.get_meilisearch()
    live = backend.index("post_en")
    task = live.add_documents([{"id": "obsolete", "title": "Obsolete"}], primary_key="id")
    assert backend.wait_for_task(task.task_uid, INDEX_WAIT_MS).status == "succeeded"

    original = search_indexer.index_content_batch
    pages = []

    async def interrupt(batch, name, strict=False):
        assert name.startswith("mdhaps-stage-") and strict and len(batch) == 1
        await original(batch, name, strict=strict)
        pages.append(batch[0]["id"])
        # The live index still serves both documents plus the obsolete one.
        assert live.get_stats().number_of_documents == 3
        if len(pages) == 2:
            raise RuntimeError("interrupted before swap")

    monkeypatch.setattr(search_indexer, "index_content_batch", interrupt)
    with pytest.raises(RuntimeError, match="interrupted before swap"):
        asyncio.run(search_indexer.reindex(batch_size=1))
    assert len(set(pages)) == 2
    assert live.get_stats().number_of_documents == 3
    assert not any(name.startswith("mdhaps-stage-") for name in search._configured_content_indexes)
    # Simulate the private index a killed process could not remove.
    orphan = f"mdhaps-stage-{uuid4().hex}-0"
    assert backend.wait_for_task(backend.create_index(orphan).task_uid, INDEX_WAIT_MS).status == "succeeded"
    monkeypatch.setattr(search_indexer, "index_content_batch", original)
    assert client.post("/api/health/operations/retry", headers=headers).json()["scheduled"] == 1
    assert asyncio.run(sync_jobs.process_due("search")) == 1
    assert live.get_stats().number_of_documents == 2
    assert not live.search("Obsolete")["hits"]
    assert len(find(client, "zebra").json()["hits"]) == 1
    assert len(find(client, "panda").json()["hits"]) == 1
    assert not any(name.startswith("mdhaps-stage-") for name in asyncio.run(search._list_indexes(backend)))
    assert not any(name.startswith("mdhaps-stage-") for name in search._configured_content_indexes)


def test_late_meili_write_after_takeover_reconciles_current_document(meili, monkeypatch):
    client, headers = meili
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create(client, headers, "river", "published", "Original", "Bank")
    path = "/api/content/post/river"
    content_id = client.get(path).json()["id"]
    entered = threading.Event()
    release = threading.Event()
    submit = Index.add_documents

    def delayed(index, documents, **kwargs):
        if documents[0]["title"] == "Original":
            entered.set()
            assert release.wait(30)
        return submit(index, documents, **kwargs)

    monkeypatch.setattr(Index, "add_documents", delayed)

    async def run():
        async with get_session_context() as session:
            sync_jobs.enqueue(session, "search", action="index", content_id=content_id, content_type="post")
            await session.commit()
        previous = asyncio.create_task(sync_jobs.process_due("search"))
        live = search.get_meilisearch().index("post_en")
        try:
            assert await asyncio.to_thread(entered.wait, 10)
            response = await asyncio.to_thread(
                client.put, path, headers=headers, json={"fields": {"title": "Newest", "body": "Bank"}}
            )
            assert response.status_code == 200, response.text
            after_expiry = utc_now() + timedelta(seconds=get_settings().sync_lease_seconds + 1)
            monkeypatch.setattr(sync_jobs, "utc_now", lambda: after_expiry)
            assert await sync_jobs.process_due("search") == 2
            assert live.search("Newest")["hits"][0]["id"] == content_id
        finally:
            release.set()
            await previous
        # This request had already passed the lease check before takeover.
        assert live.search("Original")["hits"][0]["id"] == content_id
        assert not find(client, "Original").json()["hits"]
        assert await sync_jobs.process_due("search") == 0
        settled = after_expiry + timedelta(seconds=max(5, get_settings().sync_lease_seconds) + 1)
        monkeypatch.setattr(sync_jobs, "utc_now", lambda: settled)
        assert await sync_jobs.process_due("search") == 1
        assert not live.search("Original")["hits"]
        assert live.search("Newest")["hits"][0]["source_version"] == response.json()["version"]
        assert await sync_jobs.process_due("search") == 0

    asyncio.run(run())


@pytest.mark.parametrize(("phase", "swaps"), [("before", 0), ("after", 2), ("expired", 1)])
def test_failed_rebuild_check_only_rolls_back_under_original_lease(meili, monkeypatch, phase, swaps):
    client, headers = meili
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create(client, headers, "tulip", "published", "Tulip", "Garden")
    backend = search.get_meilisearch()
    live = backend.index("post_en")
    task = live.add_documents([{"id": "obsolete", "title": "Legacy"}], primary_key="id")
    assert backend.wait_for_task(task.task_uid, INDEX_WAIT_MS).status == "succeeded"
    verify = search._verify_indexes
    swap = backend.swap_indexes
    calls = []

    def counted_swap(pairs):
        calls.append(pairs)
        return swap(pairs)

    async def mismatch(connection, expected):
        before = "post_en" not in expected
        assert live.get_stats().number_of_documents == (2 if before else 1)
        if before and phase != "before":
            return await verify(connection, expected)
        if phase == "expired":
            later = utc_now() + timedelta(seconds=get_settings().sync_lease_seconds + 1)
            monkeypatch.setattr(sync_jobs, "utc_now", lambda: later)
        [nonempty] = [check for check in expected.values() if check.sample]
        assert nonempty.count == 1
        if phase == "after":
            nonempty.sample["source_version"] = -1
        else:
            nonempty.count += 1
        await verify(connection, expected)

    monkeypatch.setattr(backend, "swap_indexes", counted_swap)
    monkeypatch.setattr(search, "_verify_indexes", mismatch)
    lease_valid = phase != "expired"
    message = "Unexpected document (count|version)" if lease_valid else None
    with pytest.raises(RuntimeError if lease_valid else sync_jobs.LeaseLost, match=message):
        asyncio.run(search_indexer.reindex())
    assert len(calls) == swaps
    assert live.get_stats().number_of_documents == (2 if lease_valid else 1)
    assert bool(live.search("Legacy")["hits"]) is lease_valid
    assert len(find(client, "Tulip").json()["hits"]) == 1

    monkeypatch.setattr(search, "_verify_indexes", verify)
    if lease_valid:
        assert client.post("/api/health/operations/retry", headers=headers).json()["scheduled"] == 1
    assert asyncio.run(sync_jobs.process_due("search")) >= 1
    assert not live.search("Legacy")["hits"]
    assert not any(name.startswith("mdhaps-stage-") for name in asyncio.run(search._list_indexes(backend)))
