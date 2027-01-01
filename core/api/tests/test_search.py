"""Per-locale search routing, document construction and indexer mutations."""

import asyncio
from contextlib import asynccontextmanager, nullcontext
from types import SimpleNamespace

import pytest
from sqlalchemy import event, select

import app.core.search as core_search
import app.services.search_indexer as search_indexer
from app.config import get_settings
from app.db.core_models import Content, User
from app.db.models.content_type import ContentType
from app.db.session import get_engine, get_session_context


def create_locale(client, headers, code="en", name="English", native_name="English", **extra):
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": code, "name": name, "native_name": native_name, **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_default_locales(client, headers):
    create_locale(client, headers, is_default=True)
    create_locale(client, headers, code="ru", name="Russian", native_name="Русский")


def create_post(client, headers, slug="hello", status="published", content_type="post", fields=None):
    response = client.post(
        f"/api/content/{content_type}",
        headers=headers,
        json={
            "content_type_id": content_type,
            "slug": slug,
            "status": status,
            "fields": fields or {"title": "Hello", "excerpt": "Intro", "body": "Text", "tags": "a, b"},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def patch_public_search(monkeypatch, result=None):
    calls = []

    async def setup_content_indexes(index_names):
        calls.append(("setup", sorted(index_names)))

    async def search_content(query, index_names, filters=None, sort=None, limit=20, offset=0, hybrid=None):
        calls.append(("search", list(index_names), filters, limit, offset, hybrid))
        return result or {"hits": [], "estimatedTotalHits": 0, "processingTimeMs": 1}

    monkeypatch.setattr("app.api.search.setup_content_indexes", setup_content_indexes)
    monkeypatch.setattr("app.api.search.search_content", search_content)
    return calls


def test_index_names_are_sanitized_and_unsafe_components_rejected():
    assert core_search.content_index_name("post", "en") == "post_en"
    assert core_search.content_index_name("post", "pt-BR") == "post_pt-br"
    assert core_search.content_index_name("My Type!", "EN") == "my-type_en"
    assert core_search.content_index_name("!!!", "en") is None
    assert core_search.content_index_name("post", "!!!") is None


def test_original_document_uses_original_fields_and_flattens_body():
    document = search_indexer.build_search_document({
        "id": "c1",
        "content_type_id": "post",
        "slug": "hello",
        "status": "draft",
        "published_at": "2026-01-01T00:00:00",
        "created_at": "2026-01-01T00:00:00",
        "updated_at": "2026-01-02T00:00:00",
        "tenant_id": None,
        "fields": {
            "title": "Original",
            "excerpt": "Excerpt",
            "body": "<p>Hello&nbsp;<b>world</b></p>",
            "author": "Ada",
            "tags": "one, two",
            "category": "news",
        },
    })

    assert document["title"] == "Original"
    assert document["body"] == "Hello world"
    assert document["tags"] == ["one", "two"]
    assert document["status"] == "draft"
    assert document["category"] == "news"


def test_translation_document_overlays_only_translated_search_fields():
    content = {
        "id": "c1",
        "content_type_id": "post",
        "slug": "hello",
        "status": "published",
        "fields": {
            "title": "Original",
            "excerpt": "Original excerpt",
            "body": "<p>Original body</p>",
            "author": "Ada",
            "tags": "one, two",
            "category": "news",
        },
    }

    document = search_indexer.build_translation_search_document(
        content,
        {"title": "Перевод", "body": "<p>Русский <b>текст</b></p>"},
    )

    assert document["title"] == "Перевод"
    assert document["body"] == "Русский текст"
    assert document["excerpt"] == "Original excerpt"
    assert document["author"] == "Ada"
    assert document["tags"] == ["one", "two"]
    assert document["slug"] == "hello"
    assert document["status"] == "published"


def test_only_published_translations_produce_localized_documents():
    content = {
        "id": "c1",
        "content_type_id": "post",
        "slug": "hello",
        "status": "published",
        "fields": {"title": "Original"},
    }
    default = SimpleNamespace(id="loc-en", code="en")
    ru = SimpleNamespace(id="loc-ru", code="ru")
    de = SimpleNamespace(id="loc-de", code="de")
    translations = [
        (SimpleNamespace(id="tr1", version=1, status="published", fields={"title": "Привет"}), ru),
        (SimpleNamespace(status="review", fields={"title": "Hallo"}), de),
    ]

    documents, deletions = search_indexer._documents_and_deletions(
        content,
        translations,
        default,
        {"loc-en", "loc-ru", "loc-de"},
        [default, ru, de],
    )

    assert [doc["title"] for doc in documents["post_en"]] == ["Original"]
    assert [doc["title"] for doc in documents["post_ru"]] == ["Привет"]
    assert "post_de" not in documents
    assert deletions == {"post_de": ["c1"]}


class MultiSearchIndex:
    def __init__(self, uid):
        self.uid = uid
        self.search_calls = []

    def search(self, query, params):
        self.search_calls.append((query, params))
        return {"hits": [], "estimatedTotalHits": 0, "processingTimeMs": 1}


class MultiSearchClient:
    def __init__(self):
        self.indexes = {}
        self.multi_queries = None

    def index(self, uid):
        return self.indexes.setdefault(uid, MultiSearchIndex(uid))

    def multi_search(self, queries):
        self.multi_queries = queries
        return {
            "results": [
                {
                    "hits": [
                        {"id": "post-hit", "_rankingScore": 0.5},
                        {"id": "post-second", "_rankingScore": 0.4},
                    ],
                    "estimatedTotalHits": 3,
                    "processingTimeMs": 4,
                },
                {
                    "hits": [{"id": "page-hit", "_rankingScore": 0.9}],
                    "estimatedTotalHits": 2,
                    "processingTimeMs": 2,
                },
            ]
        }


def test_cross_type_search_uses_multi_search_only_inside_requested_locale(monkeypatch):
    fake = MultiSearchClient()
    monkeypatch.setattr(core_search, "_meili_client", fake)

    result = asyncio.run(
        core_search.search_content("zebra", ["post_en", "page_en"], limit=1, offset=1)
    )

    assert fake.multi_queries is not None
    assert [query["indexUid"] for query in fake.multi_queries] == ["post_en", "page_en"]
    assert all(query["indexUid"].endswith("_en") for query in fake.multi_queries)
    assert all(query["offset"] == 0 for query in fake.multi_queries)
    assert all(query["limit"] == 2 for query in fake.multi_queries)
    assert [hit["id"] for hit in result["hits"]] == ["post-hit"]
    assert result["estimatedTotalHits"] == 5
    assert result["processingTimeMs"] == 4


def test_search_routes_explicit_default_and_typed_locale(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    calls = patch_public_search(monkeypatch)

    response = client.get("/api/search", params={"q": "hello", "locale": "ru"})
    assert response.status_code == 200
    assert calls[-1][1] == ["page_ru", "post_ru"]

    response = client.get("/api/search", params={"q": "hello"})
    assert response.status_code == 200
    assert calls[-1][1] == ["page_en", "post_en"]

    response = client.get("/api/search", params={"q": "hello", "locale": "ru", "content_type": "post"})
    assert response.status_code == 200
    assert calls[-1][1] == ["post_ru"]


def test_typed_search_checks_stored_and_legacy_types_without_enumerating_them(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    calls = patch_public_search(monkeypatch)

    async def seed_types():
        async with get_session_context() as session:
            user_id = await session.scalar(select(User.id))
            session.add(ContentType(name="vacant", label="No entries"))
            # Legacy/plugin types can have rows but no stored schema, even for drafts.
            session.add(
                Content(
                    content_type_id="retired",
                    slug="old",
                    status="draft",
                    created_by=user_id,
                    updated_by=user_id,
                )
            )
            await session.commit()

    asyncio.run(seed_types())
    engine = get_engine(get_settings()).sync_engine
    lookups = []

    def record_lookup(conn, cursor, statement, parameters, context, executemany):
        sql = " ".join(statement.lower().split())
        if "from content" in sql:
            lookups.append(sql)

    event.listen(engine, "before_cursor_execute", record_lookup)
    try:
        for name in ("vacant", "retired"):
            response = client.get(
                "/api/search",
                params={"q": "x", "locale": "ru", "content_type": name, "status": "draft"},
            )
            assert response.status_code == 200, response.text
            assert calls[-1][1] == [f"{name}_ru"]
            assert calls[-1][2] == f'content_type_id = "{name}" AND status = "published"'

        calls.clear()
        response = client.get("/api/search", params={"q": "x", "content_type": "absent"})
        assert response.status_code == 400
        assert response.json()["detail"] == "Unknown content type 'absent'"
        assert calls == []
    finally:
        event.remove(engine, "before_cursor_execute", record_lookup)

    # One statement per request on SQLite and PostgreSQL, including negative lookups.
    assert len(lookups) == 3
    for sql in lookups:
        assert "distinct" not in sql
        assert sql.count("exists") == 2
        assert "content_types.name =" in sql and "content.content_type_id =" in sql

    response = client.get("/api/search", params={"q": "x", "locale": "ru"})
    assert response.status_code == 200
    assert {"vacant_ru", "retired_ru"} <= set(calls[-1][1])


def test_typed_search_validates_sort_before_reporting_engine_unavailable(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)

    async def unavailable(index_names):
        assert index_names == ["post_en"]
        raise ConnectionError

    monkeypatch.setattr("app.api.search.setup_content_indexes", unavailable)
    params = {"q": "hello", "content_type": "post"}
    assert client.get("/api/search", params={**params, "sort": "title:asc"}).status_code == 400
    response = client.get("/api/search", params=params)
    assert response.status_code == 503
    assert response.json()["detail"] == "Search service unavailable"


def test_search_rejects_unknown_inactive_locale_and_invalid_type(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_locale(client, headers, code="de", name="German", native_name="Deutsch")
    assert client.put(
        "/api/i18n/locales/de", headers=headers, json={"is_active": False}
    ).status_code == 200
    calls = patch_public_search(monkeypatch)

    assert client.get("/api/search", params={"q": "x", "locale": "fr"}).status_code == 400
    assert client.get("/api/search", params={"q": "x", "locale": "de"}).status_code == 400
    assert client.get("/api/search", params={"q": "x", "content_type": 'post" OR 1=1'}).status_code == 400
    assert client.get("/api/search", params={"q": "x", "content_type": "missing_type"}).status_code == 400
    assert client.get("/api/search", params={"q": "x", "content_type": "a" * 101}).status_code == 400
    assert calls == []


def test_search_without_configured_default_locale_is_a_client_error(api, monkeypatch):
    client, headers = api
    create_locale(client, headers, is_default=False)
    calls = patch_public_search(monkeypatch)

    response = client.get("/api/search", params={"q": "hello"})

    assert response.status_code == 400
    assert calls == []


def test_suggest_uses_the_same_locale_routing(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    post = create_post(client, headers)
    tr = client.post("/api/i18n/content/post/hello/translations", headers=headers, json={
        "locale_code": "ru", "fields": {"title": "Привет"}, "status": "published"
    })
    assert tr.status_code == 201
    result = {
        "hits": [{"id": post["id"], "title": "Привет", "slug": "hello", "content_type_id": "post",
                  "status": "published", "source_version": post["version"],
                  "translation_id": tr.json()["id"], "translation_version": tr.json()["version"]}],
        "estimatedTotalHits": 1,
        "processingTimeMs": 1,
    }
    calls = patch_public_search(monkeypatch, result)

    response = client.get("/api/search/suggest", params={"q": "при", "locale": "ru"})

    assert response.status_code == 200
    assert response.json() == [{"title": "Привет", "slug": "hello", "content_type": "post"}]
    assert calls[-1][1] == ["page_ru", "post_ru"]
    result["hits"][0].pop("source_version")
    assert client.get("/api/search/suggest", params={"q": "при", "locale": "ru"}).json() == []
    assert client.get("/api/search/suggest", params={"q": "x", "locale": "missing"}).status_code == 400


def test_mutations_write_and_delete_documents_in_expected_locale_indexes(api, monkeypatch):
    client, headers = api
    added = []
    deleted = []

    async def index_content_batch(batch, index_name, strict=False):
        added.append((index_name, batch))

    async def delete_content_from_index(content_id, index_name, strict=False):
        deleted.append((content_id, index_name))

    monkeypatch.setattr(search_indexer, "index_content_batch", index_content_batch)
    monkeypatch.setattr(search_indexer, "delete_content_from_index", delete_content_from_index)

    create_default_locales(client, headers)
    post = create_post(client, headers)
    assert [index for index, _ in added] == ["post_en"]
    assert added[0][1][0]["title"] == "Hello"

    added.clear()
    created = client.post(
        "/api/i18n/content/post/hello/translations",
        headers=headers,
        json={"locale_code": "ru", "fields": {"title": "Привет"}, "status": "published"},
    )
    assert created.status_code == 201, created.text
    assert [index for index, _ in added] == ["post_en", "post_ru"]
    russian = added[1][1][0]
    assert russian["id"] == post["id"]
    assert russian["title"] == "Привет"
    assert russian["excerpt"] == "Intro"
    assert russian["slug"] == "hello"
    assert russian["status"] == "published"

    added.clear()
    updated = client.put(
        "/api/i18n/content/post/hello/translations/ru",
        headers=headers,
        json={"status": "draft"},
    )
    assert updated.status_code == 200, updated.text
    assert (post["id"], "post_ru") in deleted
    assert [index for index, _ in added] == ["post_en"]

    republished = client.put(
        "/api/i18n/content/post/hello/translations/ru",
        headers=headers,
        json={"status": "published"},
    )
    assert republished.status_code == 200, republished.text
    added.clear()
    deleted.clear()
    assert client.delete(
        "/api/i18n/content/post/hello/translations/ru", headers=headers
    ).status_code == 204
    assert (post["id"], "post_ru") in deleted
    assert all(index != "post_ru" for index, _ in added)

    deleted.clear()
    assert client.delete("/api/content/post/hello", headers=headers).status_code == 204
    assert deleted == [(post["id"], "post_en"), (post["id"], "post_ru")]


class StatsIndex:
    def __init__(self, stats):
        self.stats = stats

    def get_stats(self):
        return self.stats


class StatsClient:
    def __init__(self):
        self.stats = {
            "post_en": {"numberOfDocuments": 2, "isIndexing": False},
            "post_ru": {"numberOfDocuments": 3, "isIndexing": True},
            "post_de": {"numberOfDocuments": 100, "isIndexing": True},
            "content": {"numberOfDocuments": 1000, "isIndexing": True},
            "media": {"numberOfDocuments": 7, "isIndexing": False},
        }

    def get_indexes(self, parameters=None):
        return {"results": [SimpleNamespace(uid=uid) for uid in self.stats]}

    def index(self, uid):
        return StatsIndex(self.stats[uid])


def test_stats_aggregates_per_locale_indexes_and_keeps_compatible_shape(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    fake = StatsClient()
    monkeypatch.setattr(core_search, "_meili_client", fake)

    response = client.get("/api/search/stats", headers=headers)

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["content"]["documents"] == 5
    assert data["content"]["indexing"] is True
    assert set(data["content"]["indexes"]) == {"post_en", "post_ru"}
    assert data["media"] == {"documents": 7, "indexing": False}


def create_key(client, headers, scopes):
    response = client.post("/api/api-keys", headers=headers, json={"name": "machine", "scopes": scopes})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['key']}"}


def test_machine_read_search_scope_controls_draft_visibility(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    calls = patch_public_search(monkeypatch)
    no_search_scope = create_key(client, headers, ["read:content"])
    with_search_scope = create_key(client, headers, ["read:content", "read:search"])

    response = client.get(
        "/api/search",
        params={"q": "hello", "status": "draft", "content_type": "post"},
        headers=no_search_scope,
    )
    assert response.status_code == 200
    assert calls[-1][2] == 'content_type_id = "post" AND status = "published"'

    response = client.get(
        "/api/search",
        params={"q": "hello", "status": "draft", "content_type": "post"},
        headers=with_search_scope,
    )
    assert response.status_code == 200
    assert calls[-1][2] == 'content_type_id = "post" AND status = "draft"'


def test_machine_read_search_scope_controls_stats(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    fake = StatsClient()
    monkeypatch.setattr(core_search, "_meili_client", fake)
    no_search_scope = create_key(client, headers, ["read:content"])
    with_search_scope = create_key(client, headers, ["read:search"])

    assert client.get("/api/search/stats", headers=no_search_scope).status_code == 403
    assert client.get("/api/search/stats", headers=with_search_scope).status_code == 200


def test_reindex_and_setup_cover_active_locales_and_types(api, monkeypatch):
    client, headers = api
    added = []
    deleted = []

    async def index_content_batch(batch, index_name, strict=False):
        added.append((index_name, batch))

    async def delete_content_from_index(content_id, index_name, strict=False):
        deleted.append((content_id, index_name))

    configured = []
    swapped = []

    async def setup_content_indexes(index_names):
        configured.append(sorted(index_names))

    @asynccontextmanager
    async def stage(names, *, full):
        assert full
        yield {name: f"stage-{name}" for name in names}
        swapped.append(list(names))

    monkeypatch.setattr(search_indexer, "index_content_batch", index_content_batch)
    monkeypatch.setattr(search_indexer, "delete_content_from_index", delete_content_from_index)
    monkeypatch.setattr(search_indexer, "setup_content_indexes", setup_content_indexes)
    monkeypatch.setattr(search_indexer, "staged_indexes", stage)

    create_default_locales(client, headers)
    post = create_post(client, headers)
    created = client.post(
        "/api/i18n/content/post/hello/translations",
        headers=headers,
        json={"locale_code": "ru", "fields": {"title": "Привет"}, "status": "published"},
    )
    assert created.status_code == 201, created.text

    names = asyncio.run(search_indexer.setup_content_indexes_from_database())
    assert names == ["page_en", "page_ru", "post_en", "post_ru"]
    assert configured[-1] == names

    added.clear()
    deleted.clear()
    assert asyncio.run(search_indexer.reindex()) == 1
    assert swapped[-1] == ["page_en", "page_ru", "post_en", "post_ru"]
    assert [index for index, _ in added] == ["stage-post_en", "stage-post_ru"]
    assert added[0][1][0]["id"] == post["id"]
    assert added[1][1][0]["title"] == "Привет"


def test_dynamic_custom_type_is_indexed_lazily(api, monkeypatch):
    client, headers = api
    added = []

    async def index_content_batch(batch, index_name, strict=False):
        added.append((index_name, batch))

    async def delete_content_from_index(content_id, index_name, strict=False):
        pass

    monkeypatch.setattr(search_indexer, "index_content_batch", index_content_batch)
    monkeypatch.setattr(search_indexer, "delete_content_from_index", delete_content_from_index)

    create_default_locales(client, headers)
    created_type = client.post(
        "/api/content-types",
        headers=headers,
        json={
            "name": "note",
            "label": "Note",
            "fields": [{"name": "title", "type": "text", "label": "Title", "required": True}],
        },
    )
    assert created_type.status_code == 201, created_type.text
    note = create_post(client, headers, content_type="note", fields={"title": "Note"})

    assert added[0][0] == "note_en"
    assert added[0][1][0]["id"] == note["id"]


def test_cross_type_search_fallback_merges_hits_before_global_pagination(monkeypatch):
    search_params = {}

    class FakeIndex:
        def __init__(self, index_name):
            self.index_name = index_name

        def search(self, query, params):
            search_params[self.index_name] = params
            if self.index_name == "post_en":
                return {
                    "hits": [
                        {"id": "post-new", "published_at": "2024-03-01T00:00:00"},
                        {"id": "post-old", "published_at": "2024-01-01T00:00:00"},
                    ],
                    "estimatedTotalHits": 2,
                    "processingTimeMs": 2,
                }
            return {
                "hits": [{"id": "page-mid", "published_at": "2024-02-01T00:00:00"}],
                "estimatedTotalHits": 1,
                "processingTimeMs": 3,
            }

    class FallbackClient:
        def index(self, index_name):
            return FakeIndex(index_name)

    monkeypatch.setattr(core_search, "_meili_client", FallbackClient())

    result = asyncio.run(core_search.search_content(
        query="hello",
        index_names=["post_en", "page_en"],
        sort=["published_at:desc"],
        limit=2,
        offset=1,
    ))

    assert [hit["id"] for hit in result["hits"]] == ["page-mid", "post-old"]
    assert result["estimatedTotalHits"] == 3
    assert result["processingTimeMs"] == 3
    assert all(params["offset"] == 0 for params in search_params.values())
    assert all(params["limit"] == 3 for params in search_params.values())


def test_cross_type_search_uses_client_multi_search_when_available(monkeypatch):
    queries = []

    class FakeMeili:
        def multi_search(self, value):
            queries.extend(value)
            return {
                "results": [
                    {
                        "indexUid": "post_en",
                        "hits": [{"id": "post-hit", "published_at": "2024-02-01T00:00:00"}],
                        "estimatedTotalHits": 1,
                        "processingTimeMs": 2,
                    },
                    {
                        "index_uid": "page_en",
                        "hits": [{"id": "page-hit", "published_at": "2024-03-01T00:00:00"}],
                        "estimated_total_hits": 1,
                        "processing_time_ms": 4,
                    },
                ]
            }

    monkeypatch.setattr(core_search, "_meili_client", FakeMeili())

    result = asyncio.run(core_search.search_content(
        query="hello",
        index_names=["post_en", "page_en"],
        filters='status = "published"',
        sort=["published_at:desc"],
        limit=1,
        offset=0,
    ))

    assert [hit["id"] for hit in result["hits"]] == ["page-hit"]
    assert result["estimatedTotalHits"] == 2
    assert result["processingTimeMs"] == 4
    assert [query["indexUid"] for query in queries] == ["post_en", "page_en"]
    assert all(query["q"] == "hello" for query in queries)
    assert all(query["filter"] == 'status = "published"' for query in queries)
    assert all(query["sort"] == ["published_at:desc"] for query in queries)


def test_search_rejects_non_whitelisted_sort_before_index_setup(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    calls = patch_public_search(monkeypatch)

    response = client.get("/api/search", params={"q": "hello", "sort": "title:asc"})

    assert response.status_code == 400
    assert calls == []

    response = client.get("/api/search", params={"q": "hello", "sort": "published_at:desc"})
    assert response.status_code == 200
    assert calls


def test_duplicate_sanitized_type_index_names_are_deduplicated(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    calls = patch_public_search(monkeypatch)

    async def colliding_types(session):
        return ["My Type!", "my-type"]

    monkeypatch.setattr("app.api.search.content_types_in_use", colliding_types)

    response = client.get("/api/search", params={"q": "hello"})

    assert response.status_code == 200
    assert calls[0] == ("setup", ["my-type_en"])
    assert calls[-1][1] == ["my-type_en"]


def test_translation_deleted_while_locale_inactive_is_swept_and_not_reindexed(api, monkeypatch):

    client, headers = api
    added = []
    deleted = []

    async def index_content_batch(batch, index_name, strict=False):
        added.append((index_name, batch))

    async def delete_content_from_index(content_id, index_name, strict=False):
        deleted.append((content_id, index_name))

    async def setup_content_indexes(index_names):
        pass

    monkeypatch.setattr(search_indexer, "index_content_batch", index_content_batch)
    monkeypatch.setattr(search_indexer, "delete_content_from_index", delete_content_from_index)
    monkeypatch.setattr(search_indexer, "setup_content_indexes", setup_content_indexes)
    monkeypatch.setattr(search_indexer, "staged_indexes", lambda names, **kw: nullcontext({n: n for n in names}))

    create_default_locales(client, headers)
    post = create_post(client, headers)
    created = client.post(
        "/api/i18n/content/post/hello/translations",
        headers=headers,
        json={"locale_code": "ru", "fields": {"title": "Привет"}, "status": "published"},
    )
    assert created.status_code == 201, created.text

    original_reindex_handler = search_indexer.handle_locale_search_reindex

    async def no_reindex():
        pass

    # Isolate the mutation sweep from the authoritative reindex that a locale
    # activation/deactivation now schedules; the reactivation below uses the real one.
    monkeypatch.setattr(search_indexer, "handle_locale_search_reindex", no_reindex)
    assert client.put(
        "/api/i18n/locales/ru", headers=headers, json={"is_active": False}
    ).status_code == 200

    added.clear()
    deleted.clear()
    assert client.delete(
        "/api/i18n/content/post/hello/translations/ru", headers=headers
    ).status_code == 204
    assert (post["id"], "post_ru") in deleted

    added.clear()
    monkeypatch.setattr(search_indexer, "handle_locale_search_reindex", original_reindex_handler)
    assert client.put(
        "/api/i18n/locales/ru", headers=headers, json={"is_active": True}
    ).status_code == 200
    assert added
    assert all(index != "post_ru" for index, _ in added)


def test_locale_default_and_active_changes_schedule_search_reindex(api, monkeypatch):
    client, headers = api
    calls = []

    async def reindex_side_effect():
        calls.append("reindex")

    monkeypatch.setattr("app.services.search_indexer.handle_locale_search_reindex", reindex_side_effect)

    create_locale(client, headers, is_default=True)
    assert calls == ["reindex"]

    create_locale(client, headers, code="de", name="German", native_name="Deutsch")
    assert calls == ["reindex", "reindex"]

    assert client.put(
        "/api/i18n/locales/de", headers=headers, json={"is_default": True}
    ).status_code == 200
    assert calls == ["reindex", "reindex", "reindex"]

    create_locale(client, headers, code="ru", name="Russian", native_name="Русский")
    assert client.put(
        "/api/i18n/locales/ru", headers=headers, json={"is_active": False}
    ).status_code == 200
    assert calls == ["reindex", "reindex", "reindex", "reindex", "reindex"]


def test_delete_locale_schedules_cleanup_with_captured_types(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    calls = []

    async def cleanup_side_effect(locale_code, type_names):
        calls.append((locale_code, list(type_names)))

    monkeypatch.setattr("app.services.search_indexer.handle_deleted_locale_search_cleanup", cleanup_side_effect)

    assert client.delete("/api/i18n/locales/ru", headers=headers).status_code == 204

    assert len(calls) == 1
    assert calls[0][0] == "ru"
    assert "post" in calls[0][1]


def test_reindex_stages_inactive_targets_and_strict_write_failure_prevents_swap(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    assert client.put(
        "/api/i18n/locales/ru", headers=headers, json={"is_active": False}
    ).status_code == 200
    create_post(client, headers)

    events = []

    @asynccontextmanager
    async def stage(names, *, full):
        assert full
        events.append(("stage", sorted(names)))
        yield {name: f"stage-{name}" for name in names}
        events.append(("swap", sorted(names)))

    async def index_content_batch(batch, index_name, strict=False):
        events.append(("write", index_name, strict))
        if strict:
            raise RuntimeError("write failed")

    monkeypatch.setattr(search_indexer, "staged_indexes", stage)
    monkeypatch.setattr(search_indexer, "index_content_batch", index_content_batch)

    with pytest.raises(RuntimeError, match="write failed"):
        asyncio.run(search_indexer.reindex())

    indexes = ["page_en", "page_ru", "post_en", "post_ru"]
    assert events == [("stage", indexes), ("write", "stage-post_en", True)]
