"""Translation freshness is measured against the source for each saved language."""

import asyncio
from copy import deepcopy

import httpx
import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DBAPIError

import app.api.i18n as translation_api
from app.api import translation_center
from app.db.core_models import Content
from app.db.models.content_version import ContentVersion
from app.db.models.translation import ContentTranslation
from app.db.session import get_session_context
from app.services import translation_matrix
from tests import test_page_builder
from tests.test_content_types import create_type
from tests.test_i18n import create_locale, create_post, create_translation, translation_url
from tests.test_permissions import as_user, create_role

builder = test_page_builder.builder
CENTER = "/api/i18n/center"


def matrix(client, headers, **params):
    response = client.get(CENTER, params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_service_duration_language_by_language(api):
    client, headers = api
    create_type(
        client,
        headers,
        {
            "name": "service",
            "label": "Service",
            "fields": [
                {"name": "title", "label": "Title", "type": "text"},
                {"name": "duration", "label": "Duration", "type": "text"},
            ],
        },
    )
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers)
    create_locale(client, headers, "fr", "French", "Français")
    create_locale(client, headers, "es", "Spanish", "Español")
    result = client.post(
        "/api/content/service",
        headers=headers,
        json={
            "content_type_id": "service",
            "slug": "design",
            "status": "published",
            "fields": {"title": "Design", "duration": "12 weeks"},
        },
    )
    assert result.status_code == 201, result.text
    content_id = result.json()["id"]
    source = "/api/content/service/design"
    url = "/api/i18n/content/service/design/translations"
    for code, duration, status in [
        ("ru", "12 недель", "published"),
        ("fr", "12 semaines", "review"),
    ]:
        created = client.post(
            url,
            headers=headers,
            json={
                "locale_code": code,
                "status": status,
                "fields": {"duration": duration},
                "expected_source_version": 1,
                "expected_content_id": content_id,
            },
        )
        assert created.status_code == 201, created.text
    overview = matrix(client, headers)
    assert overview["counts"] == {
        "missing": 1,
        "stale": 0,
        "unknown": 0,
        "draft": 0,
        "review": 1,
        "published": 1,
    }
    assert overview["default_locale"]["code"] == "en"
    assert overview["content_types"] == ["service"]
    assert client.put(source, headers=headers, json={"fields": {"duration": "16 weeks"}}).is_success
    changed = matrix(client, headers, state="stale", content_id=content_id)
    assert changed["total"] == 1 and changed["counts"]["stale"] == 2
    cells = changed["items"][0]["translations"]
    assert cells["ru"] == {
        "state": "stale",
        "status": "published",
        "source_version": 1,
        "version": 1,
    }
    assert cells["fr"]["state"] == "stale" and cells["fr"]["status"] == "review"
    assert cells["es"]["state"] == "missing"
    assert client.get(CENTER + "/service/design/ru", headers=headers).json() == {
        "source_version": 1,
        "version": 2,
        "history_available": True,
        "changes": [
            {
                "kind": "changed",
                "path": "duration",
                "before": "12 weeks",
                "after": "16 weeks",
                "translated": "12 недель",
            }
        ],
        "truncated": False,
    }
    assert client.get(CENTER + "/service/design/es", headers=headers).json() == {
        "source_version": None,
        "version": 2,
        "history_available": False,
        "changes": [],
        "truncated": False,
    }
    # A status transition alone cannot acknowledge source edits.
    reviewed = client.put(url + "/fr", headers=headers, json={"status": "draft"})
    assert reviewed.json()["source_version"] == 1
    # A current version number alone cannot acknowledge a stale number.
    for fields in ({"duration": "12 недель"}, {"duration": "От 12 недель", "title": "Дом"}):
        blocked = client.put(url + "/ru", headers=headers, json={
            "fields": fields, "expected_source_version": 2, "expected_version": 1
        })
        assert blocked.status_code == 422
        assert blocked.json()["detail"]["code"] == "review_numbers"
        assert blocked.json()["detail"]["fields"] == ["duration"]
    assert matrix(client, headers, locale="ru", state="stale")["total"] == 1
    corrected = client.put(
        url + "/ru",
        headers=headers,
        json={
            "fields": {"duration": "16 недель"},
            "expected_version": 1,
            "expected_source_version": 2,
            "expected_content_id": content_id,
        },
    )
    assert corrected.status_code == 200 and corrected.json()["source_version"] == 2
    assert matrix(client, headers, locale="ru", state="stale")["total"] == 0
    filtered = matrix(client, headers, locale="fr", state="stale")
    assert filtered["total"] == 1 and sum(filtered["counts"].values()) == 1
    assert {loc["code"] for loc in filtered["locales"]} == {"ru", "fr", "es"}
    assert filtered["items"][0]["translations"]["ru"]["state"] == "published"
    explicit = {"fields": {"duration": "12 semaines"}, "confirm_numbers": True}
    assert client.put(url + "/fr", headers=headers, json=explicit).status_code == 422
    accepted = client.put(url + "/fr", headers=headers, json={**explicit, "expected_source_version": 2})
    assert accepted.status_code == 200 and accepted.json()["source_version"] == 2
    assert (
        client.get("/api/editorial/service/design", headers=headers).json()["content_id"]
        == content_id
    )


def test_nested_block_paths_and_reverted_source(builder, monkeypatch):
    client, headers, page = builder
    create_locale(client, headers)
    source = "/api/content/page/open-studio"
    url = "/api/i18n/content/page/open-studio/translations"
    original = page["fields"]["blocks"]
    ru = deepcopy(original)
    old = original[1]["items"][0]["title"]
    ru[1]["items"][0]["title"] = "Заголовок"
    assert (
        client.post(
            url,
            headers=headers,
            json={
                "locale_code": "ru",
                "fields": {"blocks": ru},
            },
        ).status_code
        == 201
    )
    blocks = deepcopy(original)
    blocks[1]["items"][0]["title"] = "Changed"
    removed = blocks.pop()
    assert client.put(source, headers=headers, json={"fields": {"blocks": blocks}}).is_success
    detail = CENTER + "/page/open-studio/ru"
    assert client.get(detail, headers=headers).json()["changes"] == [
        {
            "kind": "changed",
            "path": "blocks.1.items.0.title",
            "before": old,
            "after": "Changed",
            "translated": "Заголовок",
        },
        {
            "kind": "removed",
            "path": "blocks.3",
            "before": removed,
            "after": None,
            "translated": ru[-1],
        },
    ]
    monkeypatch.setattr(translation_center, "MAX_CHANGES", 1)
    limited = client.get(detail, headers=headers).json()
    assert limited["truncated"] and len(limited["changes"]) == 1
    assert client.post(source + "/versions/1/restore", headers=headers).is_success
    assert client.post(source + "/unpublish", headers=headers).is_success
    restored = matrix(client, headers)["items"][0]
    assert restored["version"] == 4
    assert restored["translations"]["ru"]["state"] == "draft"
    assert client.get(detail, headers=headers).json() == {
        "version": 4,
        "source_version": 1,
        "history_available": True,
        "changes": [],
        "truncated": False,
    }


def test_filters_pagination_default_translations_and_empty_matrix(api):
    client, headers = api
    empty = matrix(client, headers)
    assert empty["total"] == 0 and empty["locales"] == []
    assert empty["items"] == [] and empty["default_locale"] is None
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers)
    create_locale(client, headers, "fr", "French", "Français")
    first = create_post(client, headers, slug="first", fields={"title": "ВЕРА 20%", "body": "1"})
    second = create_post(client, headers, slug="second", status="draft")
    create_translation(client, headers, "first", "en")
    create_translation(client, headers, "second", "fr")
    assert client.put("/api/i18n/locales/fr", headers=headers, json={"is_active": False}).is_success
    page = matrix(client, headers, page_size=1)
    assert page["counts"]["draft"] == 1 and page["counts"]["missing"] == 2
    assert page["total"] == 2 and len(page["items"]) == 1
    following = matrix(client, headers, page_size=1, page=2)
    assert {page["items"][0]["id"], following["items"][0]["id"]} == {first["id"], second["id"]}
    beyond = matrix(client, headers, page_size=1, page=3)
    assert beyond["items"] == [] and beyond["counts"] == page["counts"] and beyond["total"] == 2
    assert matrix(client, headers, state="missing", locale="en")["total"] == 0
    assert matrix(client, headers, locale="en")["items"][0]["slug"] == "first"
    assert matrix(client, headers, locale="fr")["total"] == 0
    assert matrix(client, headers, content_type="page")["total"] == 0
    assert matrix(client, headers, q=" вера ")["items"][0]["id"] == first["id"]
    assert matrix(client, headers, q="%")["total"] == 1
    assert matrix(client, headers, q="SEC")["items"][0]["translations"].keys() == {"ru"}
    assert client.get(CENTER + "/post/first/en", headers=headers).json()["history_available"]
    assert client.get(CENTER + "/post/second/fr", headers=headers).status_code == 404
    assert client.get(CENTER + "/post/not-found/en", headers=headers).status_code == 404
    for params in [{"page": 0}, {"page_size": 101}, {"state": "wrong"}]:
        assert client.get(CENTER, headers=headers, params=params).status_code == 422


def test_missing_snapshot_and_legacy_null_source_are_unknown(api):
    client, headers = api
    create_locale(client, headers)
    create_locale(client, headers, "fr", "French", "Français")
    first = create_post(client, headers)
    create_post(client, headers, "other")  # A different v1 must never be used.
    create_translation(client, headers, "hello", "ru")
    legacy = create_translation(client, headers, "hello", "fr")
    assert client.put(
        "/api/content/post/hello", headers=headers, json={"fields": {"body": "new"}}
    ).is_success

    async def clear_history():
        async with get_session_context() as session:
            await session.execute(
                delete(ContentVersion).where(
                    ContentVersion.content_id == first["id"], ContentVersion.version == 1
                )
            )
            await session.execute(
                update(ContentTranslation)
                .where(ContentTranslation.id == legacy["id"])
                .values(source_version=None)
            )
            await session.commit()

    asyncio.run(clear_history())
    data = matrix(client, headers, state="unknown")
    assert data["total"] == 1 and data["counts"]["unknown"] == 2
    assert data["counts"]["stale"] == 0
    for code, revision in [("ru", 1), ("fr", None)]:
        assert client.get(CENTER + "/post/hello/" + code, headers=headers).json() == {
            "source_version": revision,
            "version": 2,
            "history_available": False,
            "changes": [],
            "truncated": False,
        }


def test_ten_languages_filtered_counts_and_complete_page_rows(api):
    client, headers = api
    create_post(client, headers, "alpha", fields={"title": "ЖИЛЬЁ 20%_A", "body": "One"})
    create_post(client, headers, "beta", fields={"title": "ЖИЛЬЁ 20%_B", "body": "Two"})
    create_post(client, headers, "elsewhere", fields={"title": "ЖИЛЬЁ 20 кв", "body": "Three"})
    # Joining from originals must never introduce a phantom language.
    assert matrix(client, headers)["total"] == 0
    create_locale(client, headers, "en", "English", "English", is_default=True)
    targets = set("ru fr de it pt ar ja zh hi".split())
    for code in sorted(targets):
        create_locale(client, headers, code, code, code)
    create_translation(client, headers, "alpha", "ru", status="published")
    create_translation(client, headers, "beta", "fr", status="review")
    create_translation(client, headers, "beta", "ja", status="published")
    params = {"q": "жильё 20%_", "content_type": "post", "page_size": 1}
    all_cells = matrix(client, headers, **params)
    assert all_cells["total"] == 2
    assert all_cells["counts"]["missing"] == 15
    assert sum(all_cells["counts"].values()) == 18
    assert (
        matrix(client, headers, **params, page=2)["items"][0]["slug"]
        != all_cells["items"][0]["slug"]
    )
    language = matrix(client, headers, **params, locale="ru", state="missing")
    assert language["total"] == 1 and language["counts"]["published"] == 1
    assert language["counts"]["missing"] == 1 and sum(language["counts"].values()) == 2
    entry = language["items"][0]
    assert entry["slug"] == "beta" and set(entry["translations"]) == targets
    assert entry["translations"]["fr"]["state"] == "review"
    assert entry["translations"]["ja"]["state"] == "published"
    past = matrix(client, headers, **params, locale="ru", state="missing", page=2)
    assert past["items"] == [] and past["counts"] == language["counts"]
    assert client.get(CENTER, headers=headers, params={"q": "a\x00b"}).status_code == 422


def test_access_requires_reading_originals_as_well_as_translations(api):
    client, admin = api
    create_locale(client, admin)
    create_post(client, admin, status="draft")
    role = create_role(client, admin, "basic", ["translations:read", "versions:read"])
    _, limited = as_user(client, admin, "basic", role)
    role = create_role(client, admin, "linguist", ["translations:write"])
    _, translator = as_user(client, admin, "linguist", role)
    for path in [CENTER, CENTER + "/post/hello/ru"]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers=limited).status_code == 403
        assert client.get(path, headers=translator).status_code == 200


def test_matrix_refreshes_only_changed_originals_and_tracks_deletions(api, monkeypatch):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers)
    first = create_post(client, headers, "alpha")
    second = create_post(client, headers, "beta")
    loads = []
    load = translation_matrix.load_entries

    async def watch(session, codes, changed):
        loads.append(changed)
        return await load(session, codes, changed)

    monkeypatch.setattr(translation_matrix, "load_entries", watch)
    assert matrix(client, headers)["counts"]["missing"] == 2
    assert matrix(client, headers, state="draft")["total"] == 0
    assert loads.count(None) == 1
    create_translation(client, headers, "alpha", "ru")
    assert matrix(client, headers, state="draft")["total"] == 1
    assert loads == [None, {first["id"]}]
    create_translation(client, headers, "alpha", "en")
    assert len(matrix(client, headers)["locales"]) == 2
    assert client.delete(translation_url("alpha", "en"), headers=headers).status_code == 204
    assert [item["code"] for item in matrix(client, headers)["locales"]] == ["ru"]
    url = "/api/content/post/alpha"
    assert client.put(url, headers=headers, json={"fields": {"title": "САД 20%_"}}).is_success
    result = matrix(client, headers, q="сад 20%_", state="stale")
    assert result["counts"]["stale"] == 1 and result["items"][0]["id"] == first["id"]
    assert client.delete(url, headers=headers).status_code == 204
    remaining = matrix(client, headers)
    assert first["id"] in loads[-1] and loads.count(None) == 1
    assert remaining["total"] == remaining["counts"]["missing"] == 1
    assert remaining["items"][0]["id"] == second["id"]
    assert client.put("/api/i18n/locales/ru", headers=headers, json={"is_active": False}).is_success
    empty = matrix(client, headers)
    assert empty["total"] == 0 and empty["content_types"] == ["post"]
    assert loads.count(None) == 2


def test_concurrent_matrix_queries_share_initial_scan_and_keep_separate_filters(api, monkeypatch):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers, "alpha")
    create_post(client, headers, "beta")
    create_translation(client, headers, "alpha", "ru")
    load = translation_matrix.load_entries
    scans = 0

    async def watch(session, codes, changed):
        nonlocal scans
        if changed is None:
            scans += 1
            await asyncio.sleep(0.05)
        return await load(session, codes, changed)

    monkeypatch.setattr(translation_matrix, "load_entries", watch)

    async def concurrent_requests():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            return await asyncio.gather(
                *(
                    http.get(CENTER, headers=headers, params={"state": state})
                    for state in ("draft", "missing") * 3
                )
            )

    results = asyncio.run(concurrent_requests())
    assert scans == 1
    for index, response in enumerate(results):
        assert response.status_code == 200
        assert response.json()["items"][0]["slug"] == ("alpha", "beta")[index % 2]


def test_source_expectation_rejects_stale_fields_and_slug_reuse(api):
    client, headers = api
    create_locale(client, headers)
    post = create_post(client, headers)
    url = translation_url("hello", "ru")
    create = url.removesuffix("/ru")
    original = "/api/content/post/hello"
    data = {
        "locale_code": "ru",
        "fields": {"title": "Текст"},
        "expected_source_version": 1,
        "expected_content_id": post["id"],
    }
    assert client.delete(original, headers=headers).status_code == 204
    replacement = create_post(client, headers)
    conflict = client.post(create, headers=headers, json=data)
    assert conflict.status_code == 409 and conflict.json()["detail"]["code"] == "source_conflict"
    data["expected_content_id"] = replacement["id"]
    assert client.put(original, headers=headers, json={"fields": {"body": "new"}}).is_success
    assert client.post(create, headers=headers, json=data).status_code == 409
    existing = create_translation(client, headers, "hello", "ru")
    conflict = client.put(url, headers=headers, json={**data, "expected_version": 1})
    assert conflict.status_code == 409 and conflict.json()["detail"]["version"] == 2
    assert client.get(url, headers=headers).json() == existing
    assert client.put(url, headers=headers, json={"expected_source_version": 0}).status_code == 422


def test_concurrent_source_write_is_blocked_or_detected_before_commit(api, monkeypatch):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    existing = create_translation(client, headers, "hello", "ru")
    url = translation_url("hello", "ru")
    flush = translation_api.flush_translation_change
    sqlite = False

    async def write_before_flush(session):
        nonlocal sqlite
        sqlite = session.get_bind().dialect.name == "sqlite"
        if sqlite:
            # PostgreSQL holds FOR SHARE. SQLite must recheck after acquiring the writer lock.
            saved = await asyncio.to_thread(
                client.put,
                "/api/content/post/hello",
                headers=headers,
                json={"fields": {"body": "v2"}},
            )
            assert saved.status_code == 200
        else:
            async with get_session_context() as other:
                with pytest.raises(DBAPIError) as error:
                    await other.scalar(select(Content.id).with_for_update(nowait=True))
                assert error.value.orig.sqlstate == "55P03"  # PostgreSQL lock_not_available.
        await flush(session)

    monkeypatch.setattr(translation_api, "flush_translation_change", write_before_flush)
    result = client.put(
        url,
        headers=headers,
        json={
            "fields": {"title": "Changed"},
            "expected_source_version": 1,
        },
    )
    if sqlite:
        assert result.status_code == 409 and result.json()["detail"]["code"] == "source_conflict"
        assert client.get(url, headers=headers).json() == existing
    else:
        assert result.status_code == 200
