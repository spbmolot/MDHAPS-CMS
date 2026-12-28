"""Internationalization: locale CRUD, translation CRUD and draft visibility.

The single-translation endpoint (GET .../translations/{locale}) is public so a
theme can render published translations without a token. The regression tests
below pin the access rule: anonymous requests see a translation only when both
the translation and the content itself are published; draft or review
translations answer 404 (as if missing) and require a contributor token.
"""

import asyncio
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from typing import Any

import pytest
from fastapi.testclient import TestClient

import app.api.i18n as translation_api
from alembic import command
from app.db.init_db import _alembic_config


def create_locale(
    client: TestClient,
    headers: dict[str, str],
    code: str = "ru",
    name: str = "Russian",
    native_name: str = "Русский",
    **extra: object,
) -> dict[str, Any]:
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": code, "name": name, "native_name": native_name, **extra},
    )
    assert response.status_code == 201, response.text
    locale: dict[str, Any] = response.json()
    return locale


def create_post(client, headers, slug="hello", status="published", fields=None):
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={
            "content_type_id": "post",
            "slug": slug,
            "status": status,
            "fields": fields or {"title": "Hello", "body": "Text"},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_translation(client, headers, slug, locale_code, status="draft", fields=None):
    response = client.post(
        f"/api/i18n/content/post/{slug}/translations",
        headers=headers,
        json={
            "locale_code": locale_code,
            "fields": fields or {"title": "Привет", "body": "Текст"},
            "status": status,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def translation_url(slug, locale_code):
    return f"/api/i18n/content/post/{slug}/translations/{locale_code}"


def roles(client, headers):
    items = client.get("/api/admin/roles", headers=headers).json()["items"]
    return {r["name"]: r["id"] for r in items}


def add_user(client, headers, name, role_id, password="password123"):
    response = client.post(
        "/api/admin/users",
        headers=headers,
        json={"email": f"{name}@example.com", "username": name,
              "password": password, "role_id": role_id},
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def bearer(client, name, password="password123"):
    tokens = client.post(
        "/api/auth/login", json={"email": f"{name}@example.com", "password": password}
    ).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}


# --- locales: permissions -----------------------------------------------------

def test_admin_can_create_and_list_locales(api):
    client, headers = api
    locale = create_locale(client, headers)
    assert locale["code"] == "ru"
    assert locale["is_active"] is True

    # The locale list is public: the theme needs it without a token
    listing = client.get("/api/i18n/locales")
    assert listing.status_code == 200
    assert [loc["code"] for loc in listing.json()] == ["ru"]


def test_anonymous_cannot_create_update_or_delete_locales(api):
    client, headers = api
    create_locale(client, headers)

    payload = {"code": "de", "name": "German", "native_name": "Deutsch"}
    assert client.post("/api/i18n/locales", json=payload).status_code == 401
    assert client.put("/api/i18n/locales/ru", json={"name": "x"}).status_code == 401
    assert client.delete("/api/i18n/locales/ru").status_code == 401


def test_locale_code_must_be_unique(api):
    client, headers = api
    create_locale(client, headers)

    duplicate = client.post(
        "/api/i18n/locales", headers=headers,
        json={"code": "ru", "name": "Copy", "native_name": "Copy"},
    )
    assert duplicate.status_code == 409


def test_locale_validation_rejects_bad_code(api):
    client, headers = api
    response = client.post(
        "/api/i18n/locales", headers=headers,
        json={"code": "R!", "name": "Bad", "native_name": "Bad"},
    )
    assert response.status_code == 422


def test_admin_can_update_locale_and_default_is_exclusive(api):
    client, headers = api
    create_locale(client, headers, is_default=True)
    create_locale(client, headers, code="de", name="German", native_name="Deutsch")

    response = client.put("/api/i18n/locales/de", headers=headers, json={"is_default": True})
    assert response.status_code == 200

    listed = {loc["code"]: loc for loc in client.get("/api/i18n/locales?active_only=false").json()}
    assert listed["de"]["is_default"] is True
    assert listed["ru"]["is_default"] is False

    updated = client.put(
        "/api/i18n/locales/ru", headers=headers, json={"is_active": False, "direction": "ltr"}
    )
    assert updated.json()["is_active"] is False
    # Inactive locales are hidden from the public default listing
    public_codes = [loc["code"] for loc in client.get("/api/i18n/locales").json()]
    assert "ru" not in public_codes


def test_active_default_locale_cannot_be_deactivated(api):
    client, headers = api
    create_locale(client, headers, is_default=True)

    response = client.put("/api/i18n/locales/ru", headers=headers, json={"is_active": False})

    assert response.status_code == 400
    listed = {loc["code"]: loc for loc in client.get("/api/i18n/locales?active_only=false").json()}
    assert listed["ru"]["is_default"] is True
    assert listed["ru"]["is_active"] is True


def test_default_locale_cannot_be_deleted(api):
    client, headers = api
    create_locale(client, headers, is_default=True)
    create_locale(client, headers, code="de", name="German", native_name="Deutsch")

    assert client.delete("/api/i18n/locales/ru", headers=headers).status_code == 400
    assert client.delete("/api/i18n/locales/de", headers=headers).status_code == 204
    assert client.delete("/api/i18n/locales/de", headers=headers).status_code == 404


# --- translations: CRUD -------------------------------------------------------

def test_create_translation_calculates_progress(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)

    full = create_translation(client, headers, "hello", "ru")
    assert full["status"] == "draft"
    assert full["progress"] == 100  # both original fields translated
    assert full["locale_code"] == "ru"

    client.post(
        "/api/content/post", headers=headers,
        json={"content_type_id": "post", "slug": "partial",
              "fields": {"title": "T", "body": "B"}},
    )
    half = create_translation(client, headers, "partial", "ru", fields={"title": "Половина"})
    assert half["progress"] == 50


def test_translation_create_requires_auth(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)

    response = client.post(
        "/api/i18n/content/post/hello/translations",
        json={"locale_code": "ru", "fields": {"title": "x"}, "status": "draft"},
    )
    assert response.status_code == 401


def test_translation_create_is_idempotent_safe(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru")

    duplicate = client.post(
        "/api/i18n/content/post/hello/translations", headers=headers,
        json={"locale_code": "ru", "fields": {"title": "x"}, "status": "draft"},
    )
    assert duplicate.status_code == 409


def test_translation_create_validates_references(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)

    missing_content = client.post(
        "/api/i18n/content/post/ghost/translations", headers=headers,
        json={"locale_code": "ru", "fields": {}, "status": "draft"},
    )
    assert missing_content.status_code == 404

    missing_locale = client.post(
        "/api/i18n/content/post/hello/translations", headers=headers,
        json={"locale_code": "fr", "fields": {}, "status": "draft"},
    )
    assert missing_locale.status_code == 404


def test_update_translation(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru")

    response = client.put(
        translation_url("hello", "ru"), headers=headers,
        json={"fields": {"title": "Обновлено"}, "status": "review"},
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["fields"] == {"title": "Обновлено"}
    assert updated["status"] == "review"
    assert updated["progress"] == 50  # recalculated from the new field set

    assert client.put(translation_url("hello", "ru"), json={"status": "draft"}).status_code == 401


def test_delete_translation_requires_admin(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru")

    assert client.delete(translation_url("hello", "ru")).status_code == 401

    # An editor (no admin role) may not delete translations either
    client.post("/api/admin/roles", headers=headers, json={"name": "editor"})
    editor_role = roles(client, headers)["editor"]
    add_user(client, headers, "ed", editor_role)
    editor = bearer(client, "ed")
    assert client.delete(translation_url("hello", "ru"), headers=editor).status_code == 403

    assert client.delete(translation_url("hello", "ru"), headers=headers).status_code == 204
    assert client.get(translation_url("hello", "ru"), headers=headers).status_code == 404


def test_contributor_can_create_and_update_translations(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)

    client.post("/api/admin/roles", headers=headers, json={"name": "contributor"})
    contributor_role = roles(client, headers)["contributor"]
    add_user(client, headers, "writer", contributor_role)
    writer = bearer(client, "writer")

    created = client.post(
        "/api/i18n/content/post/hello/translations", headers=writer,
        json={"locale_code": "ru", "fields": {"title": "Привет"}, "status": "draft"},
    )
    assert created.status_code == 201, created.text

    updated = client.put(
        translation_url("hello", "ru"), headers=writer, json={"status": "review"}
    )
    assert updated.status_code == 200


def test_list_translations_requires_auth_and_reports_missing_locales(api):
    client, headers = api
    create_locale(client, headers)
    create_locale(client, headers, code="de", name="German", native_name="Deutsch")
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru")

    url = "/api/i18n/content/post/hello/translations"
    assert client.get(url).status_code == 401

    listing = client.get(url, headers=headers).json()
    assert listing["total"] == 1
    assert [item["locale_code"] for item in listing["items"]] == ["ru"]
    assert [loc["code"] for loc in listing["missing_locales"]] == ["de"]
    assert sorted(loc["code"] for loc in listing["available_locales"]) == ["de", "ru"]


# --- public visibility of translations (regression: drafts must not leak) -----

def test_public_reads_only_published_translations(api):
    client, headers = api
    create_locale(client, headers)
    create_locale(client, headers, code="de", name="German", native_name="Deutsch")
    create_post(client, headers)  # published content
    create_translation(client, headers, "hello", "ru", status="published",
                       fields={"title": "Привет", "body": "Текст"})
    create_translation(client, headers, "hello", "de", status="draft")

    # Anonymous: published translation of published content is visible
    public = client.get(translation_url("hello", "ru"))
    assert public.status_code == 200
    assert public.json()["fields"]["title"] == "Привет"
    assert public.json()["status"] == "published"

    # Anonymous: a draft translation answers 404, exactly like a missing one
    assert client.get(translation_url("hello", "de")).status_code == 404

    # Admin with a token sees both, any status
    draft = client.get(translation_url("hello", "de"), headers=headers)
    assert draft.status_code == 200
    assert draft.json()["status"] == "draft"


def test_public_cannot_read_review_translations(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru", status="review")

    assert client.get(translation_url("hello", "ru")).status_code == 404
    assert client.get(translation_url("hello", "ru"), headers=headers).status_code == 200


def test_public_cannot_read_translations_of_unpublished_content(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers, status="draft")  # the content itself is a draft
    create_translation(client, headers, "hello", "ru", status="published")

    # Even a published translation stays hidden while the content is a draft
    assert client.get(translation_url("hello", "ru")).status_code == 404
    assert client.get(translation_url("hello", "ru"), headers=headers).status_code == 200

    # Publishing the content makes the published translation public
    assert client.post("/api/content/post/hello/publish", headers=headers).status_code == 200
    assert client.get(translation_url("hello", "ru")).status_code == 200


def test_translation_visibility_transitions_follow_status(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru", status="draft")

    assert client.get(translation_url("hello", "ru")).status_code == 404

    assert client.put(
        translation_url("hello", "ru"), headers=headers, json={"status": "published"}
    ).status_code == 200
    assert client.get(translation_url("hello", "ru")).status_code == 200

    # Unpublishing the translation hides it from the public again
    assert client.put(
        translation_url("hello", "ru"), headers=headers, json={"status": "draft"}
    ).status_code == 200
    assert client.get(translation_url("hello", "ru")).status_code == 404


def test_contributor_token_sees_draft_translations(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru", status="draft")

    client.post("/api/admin/roles", headers=headers, json={"name": "contributor"})
    contributor_role = roles(client, headers)["contributor"]
    add_user(client, headers, "writer", contributor_role)
    writer = bearer(client, "writer")

    assert client.get(translation_url("hello", "ru")).status_code == 404
    visible = client.get(translation_url("hello", "ru"), headers=writer)
    assert visible.status_code == 200
    assert visible.json()["status"] == "draft"


def test_inactive_locale_translation_hidden_from_public(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru", status="published")

    assert client.get(translation_url("hello", "ru")).status_code == 200

    # A deactivated locale must disappear from the public site entirely:
    # the same 404 an unknown locale answers, so the state is not leaked
    response = client.put("/api/i18n/locales/ru", headers=headers, json={"is_active": False})
    assert response.status_code == 200
    assert client.get(translation_url("hello", "ru")).status_code == 404

    # Contributors and above still see the translation as before
    assert client.get(translation_url("hello", "ru"), headers=headers).status_code == 200

    client.post("/api/admin/roles", headers=headers, json={"name": "contributor"})
    contributor_role = roles(client, headers)["contributor"]
    add_user(client, headers, "writer", contributor_role)
    writer = bearer(client, "writer")
    assert client.get(translation_url("hello", "ru"), headers=writer).status_code == 200

    # Reactivating the locale makes the published translation public again
    client.put("/api/i18n/locales/ru", headers=headers, json={"is_active": True})
    assert client.get(translation_url("hello", "ru")).status_code == 200


def test_invalid_token_is_not_treated_as_anonymous(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru", status="published")

    bad = {"Authorization": "Bearer not-a-real-token"}
    assert client.get(translation_url("hello", "ru"), headers=bad).status_code == 401


def create_machine_key(client, headers, scopes):
    response = client.post("/api/api-keys", headers=headers, json={"name": "machine", "scopes": scopes})
    assert response.status_code == 201, response.text
    key = response.json()["key"]
    return {"Authorization": f"Bearer {key}"}


def test_translation_reads_and_writes_enforce_machine_content_scopes(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)

    media_key = create_machine_key(client, headers, ["read:media"])
    read_key = create_machine_key(client, headers, ["read:content"])
    write_key = create_machine_key(client, headers, ["write:content"])

    list_url = "/api/i18n/content/post/hello/translations"
    stats_url = "/api/i18n/stats/translations"
    for url in (list_url, stats_url):
        assert client.get(url, headers=media_key).status_code == 403
        assert client.get(url, headers=read_key).status_code == 200

    denied_create = client.post(
        list_url,
        headers=read_key,
        json={"locale_code": "ru", "fields": {"title": "Привет"}, "status": "draft"},
    )
    assert denied_create.status_code == 403

    created = client.post(
        list_url,
        headers=write_key,
        json={"locale_code": "ru", "fields": {"title": "Привет"}, "status": "draft"},
    )
    assert created.status_code == 201, created.text

    updated = client.put(
        translation_url("hello", "ru"),
        headers=write_key,
        json={"status": "review"},
    )
    assert updated.status_code == 200, updated.text

    deleted = client.delete(translation_url("hello", "ru"), headers=write_key)
    assert deleted.status_code == 204, deleted.text


def test_machine_keys_cannot_manage_locales_even_with_wildcard_scope(api):
    client, headers = api
    create_locale(client, headers)
    wildcard_key = create_machine_key(client, headers, ["*"])

    payload = {"code": "de", "name": "German", "native_name": "Deutsch"}
    assert client.post("/api/i18n/locales", headers=wildcard_key, json=payload).status_code == 403
    assert client.put("/api/i18n/locales/ru", headers=wildcard_key, json={"name": "x"}).status_code == 403
    assert client.delete("/api/i18n/locales/ru", headers=wildcard_key).status_code == 403


def test_update_translation_rejects_invalid_status(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru")

    response = client.put(
        translation_url("hello", "ru"), headers=headers,
        json={"status": "bogus"},
    )
    assert response.status_code == 422, response.text

    # The stored translation is untouched by the rejected update
    current = client.get(translation_url("hello", "ru"), headers=headers).json()
    assert current["status"] == "draft"
    assert current["fields"] == {"title": "Привет", "body": "Текст"}


def test_update_translation_accepts_valid_status(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru")

    response = client.put(
        translation_url("hello", "ru"), headers=headers,
        json={"status": "published"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "published"


def test_translation_revision_protects_updates_status_and_delete(api):
    client, headers = api
    create_locale(client, headers)
    create_locale(client, headers, "es", "Spanish", "Español")
    post = create_post(client, headers)
    russian = create_translation(client, headers, "hello", "ru")
    spanish = create_translation(client, headers, "hello", "es")
    url = translation_url("hello", "ru")
    assert russian["version"] == spanish["version"] == 1
    version = {"expected_version": 1, "expected_id": russian["id"]}
    fields = {**russian["fields"], "title": "Заголовок первого редактора"}
    change = client.put(url, headers=headers, json={**version, "fields": fields, "status": "published"})
    assert change.status_code == 200
    assert change.json()["version"] == 2

    # A full stale form, a status-only action and a stale delete all fail.
    stale = {"fields": {**russian["fields"], "body": "Мой текст"}, "status": "draft"}
    for rejected in (
        client.put(url, headers=headers, json={**version, **stale}),
        client.put(url, headers=headers, json={"expected_version": 1, "status": "review"}),
        client.delete(url, headers=headers, params=version),
    ):
        assert rejected.status_code == 409
        assert rejected.json()["detail"]["code"] == "version_conflict"

    current = client.get(url).json()
    assert current["fields"] == fields
    assert current["version"] == 2
    assert current["status"] == "published"
    assert client.get("/api/content/post/hello").json()["version"] == post["version"]
    audit = client.get("/api/audit-log", headers=headers, params={"entity_id": russian["id"]})
    assert sorted(item["action"] for item in audit.json()["items"]) == ["translation.create", "translation.update"]
    listing = client.get("/api/i18n/content/post/hello/translations", headers=headers).json()
    assert {t["locale_code"]: t["version"] for t in listing["items"]} == {"ru": 2, "es": 1}
    saved = client.put(url, headers=headers, json={"expected_version": 2, "status": "review"})
    assert saved.json()["version"] == 3
    assert client.get(url).status_code == 404
    assert client.delete(url, headers=headers, params={"expected_version": 3}).status_code == 204


def test_deleted_or_recreated_translation_is_not_overwritten_by_old_editor(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    first = create_translation(client, headers, "hello", "ru")
    url = translation_url("hello", "ru")
    version = {"expected_version": first["version"], "expected_id": first["id"]}
    assert client.delete(url, headers=headers, params=version).status_code == 204
    assert client.put(url, headers=headers, json={**version, "status": "review"}).status_code == 409
    assert client.delete(url, headers=headers).status_code == 404
    second = create_translation(client, headers, "hello", "ru")
    assert second["id"] != first["id"]
    assert second["version"] == first["version"]
    assert client.put(url, headers=headers, json={**version, "status": "published"}).status_code == 409
    assert client.delete(url, headers=headers, params=version).status_code == 409
    assert client.put(url, headers=headers, json={"expected_version": 0}).status_code == 422
    assert client.delete(url, headers=headers, params={"expected_version": -1}).status_code == 422
    assert client.get(url, headers=headers).json() == second


@pytest.mark.parametrize("create", [False, True])
def test_concurrent_translation_writers_have_one_winner(api, monkeypatch, create):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers)
    url = translation_url("hello", "ru")
    if not create:
        create_translation(client, headers, "hello", "ru")
    barrier = threading.Barrier(2, timeout=15)
    original_flush = translation_api.flush_translation_change

    async def overlap(session):
        # Both requests read the same DB state before the first write.
        await asyncio.to_thread(barrier.wait)
        await original_flush(session)

    monkeypatch.setattr(translation_api, "flush_translation_change", overlap)

    def save(title):
        data = {"fields": {"title": title}}
        if create:
            return client.post(url.removesuffix("/ru"), headers=headers, json={**data, "locale_code": "ru"})
        return client.put(url, headers=headers, json=data)  # pre-version client, still protected in-flight

    with ThreadPoolExecutor(max_workers=2) as pool:
        winner, conflict = sorted(pool.map(save, ["A", "B"]), key=lambda response: response.status_code)
    assert winner.status_code == (201 if create else 200)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "version_conflict"
    current = client.get(url, headers=headers).json()
    assert current["fields"] == winner.json()["fields"]
    assert current["version"] == (1 if create else 2)


def test_migration_016_keeps_existing_translation_and_seeds_version(tmp_path):
    path = tmp_path / "translation.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{path}")
    command.upgrade(cfg, "015")
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            INSERT INTO roles (id, name) VALUES ('r', 'example');
            INSERT INTO users (id,email,username,password_hash,role_id) VALUES ('u','a@b.test','test','-', 'r');
            INSERT INTO content (id,content_type_id,slug,created_by,updated_by) VALUES ('c','post','hello','u','u');
            INSERT INTO content_translations (id,content_id,locale_id,fields,status,progress)
            SELECT 't','c',id,'{"title":"Old"}','published',50 FROM locales WHERE code='en';
        """)
    for target in ("016", "015", "016"):
        operation = command.upgrade if target == "016" else command.downgrade
        operation(cfg, target)
        with closing(sqlite3.connect(path)) as db:
            row = db.execute("SELECT fields,status,progress FROM content_translations WHERE id='t'").fetchone()
            assert row == ('{"title":"Old"}', "published", 50)
            if target == "016":
                assert db.execute("SELECT version FROM content_translations").fetchone() == (1,)
            else:
                assert "version" not in {r[1] for r in db.execute("PRAGMA table_info(content_translations)")}
    command.upgrade(cfg, "017")
    command.upgrade(cfg, "head")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT channel, payload FROM sync_jobs").fetchall() == [
            ("search", '{"action": "locales"}')
        ]
