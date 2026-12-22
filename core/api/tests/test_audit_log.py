"""Audit log: write coverage, redaction, filtering and access control."""

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.services.audit import REDACTED, redact_payload
from app.services.scheduling import process_due_content


def audit_page(client, admin, **params):
    response = client.get("/api/audit-log", headers=admin, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def audit_items(client, admin, **params):
    return audit_page(client, admin, **params)["items"]


def one_audit(client, admin, **params):
    items = audit_items(client, admin, **params)
    assert len(items) == 1, items
    return items[0]


def create_post(client, headers, slug="audited-post", fields=None, **extra):
    payload = {
        "content_type_id": "post",
        "slug": slug,
        "fields": fields or {"title": "Audited", "body": "Body"},
        **extra,
    }
    response = client.post("/api/content/post", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def roles_by_name(client, admin):
    response = client.get("/api/admin/roles", headers=admin)
    assert response.status_code == 200, response.text
    return {item["name"]: item["id"] for item in response.json()["items"]}


def ensure_editor_role(client, admin):
    roles = roles_by_name(client, admin)
    if "editor" not in roles:
        response = client.post("/api/admin/roles", headers=admin, json={"name": "editor"})
        assert response.status_code == 200, response.text
        roles = roles_by_name(client, admin)
    return roles["editor"]


def create_user(client, admin, username="editor1", password="password123"):
    role_id = ensure_editor_role(client, admin)
    response = client.post(
        "/api/admin/users",
        headers=admin,
        json={
            "email": f"{username}@example.com",
            "username": username,
            "password": password,
            "role_id": role_id,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def bearer(login_response):
    assert login_response.status_code == 200, login_response.text
    return {"Authorization": f"Bearer {login_response.json()['access_token']}"}


def test_redaction_is_recursive_and_covers_secret_key_spellings():
    payload = {
        "password": "pw",
        "nested": {
            "webhook_secret": "hook",
            "access_token": "token",
            "plugin_api_key": "plugin-key",
            "apiKey": "camel-key",
            "keyHash": "camel-hash",
            "authorization": "Bearer x",
            "key_hash": "hash",
            "key": "raw-api-key",
            "safe": "visible",
        },
        "items": [{"current_password": "old"}, "plain"],
    }

    redacted = redact_payload(payload)

    assert redacted["password"] == REDACTED
    assert redacted["nested"]["webhook_secret"] == REDACTED
    assert redacted["nested"]["access_token"] == REDACTED
    assert redacted["nested"]["plugin_api_key"] == REDACTED
    assert redacted["nested"]["apiKey"] == REDACTED
    assert redacted["nested"]["keyHash"] == REDACTED
    assert redacted["nested"]["authorization"] == REDACTED
    assert redacted["nested"]["key_hash"] == REDACTED
    assert redacted["nested"]["key"] == REDACTED
    assert redacted["nested"]["safe"] == "visible"
    assert redacted["items"][0]["current_password"] == REDACTED
    assert redacted["items"][1] == "plain"


def test_content_mutation_is_audited_but_reads_are_not(api):
    client, admin = api
    created = create_post(client, admin)

    row = one_audit(client, admin, action="content.create", entity_id=created["id"])
    assert row["entity_type"] == "content"
    assert row["payload"]["slug"] == "audited-post"
    assert row["payload"]["fields"]["title"] == "Audited"
    assert row["actor_label"] == "admin@example.com"
    assert row["ip"]

    total_after_create = audit_page(client, admin)["total"]
    assert client.get("/api/content/post", headers=admin).status_code == 200
    assert client.get(f"/api/content/post/{created['slug']}", headers=admin).status_code == 200
    assert audit_page(client, admin)["total"] == total_after_create


def test_content_payload_contains_field_diffs_and_never_contains_secrets(api):
    client, admin = api
    secret_fields = {
        "title": "Before",
        "body": "Body",
        "password": "content-secret",
        "nested": {"token": "field-token", "api_key": "field-key", "public": "shown"},
    }
    created = create_post(client, admin, slug="secret-diff", fields=secret_fields)

    created_row = one_audit(client, admin, action="content.create", entity_id=created["id"])
    assert created_row["payload"]["fields"]["title"] == "Before"
    assert created_row["payload"]["fields"]["password"] == REDACTED
    assert created_row["payload"]["fields"]["nested"]["token"] == REDACTED
    assert created_row["payload"]["fields"]["nested"]["api_key"] == REDACTED
    assert created_row["payload"]["fields"]["nested"]["public"] == "shown"

    updated = client.put(
        "/api/content/post/secret-diff",
        headers=admin,
        json={"fields": {"title": "After"}},
    )
    assert updated.status_code == 200, updated.text

    updated_row = one_audit(client, admin, action="content.update", entity_id=created["id"])
    title_diff = updated_row["payload"]["changes"]["fields"]["title"]
    assert title_diff == {"old": "Before", "new": "After"}
    audit_text = client.get("/api/audit-log", headers=admin).text
    assert "content-secret" not in audit_text
    assert "field-token" not in audit_text
    assert "field-key" not in audit_text


def test_publish_unpublish_restore_and_scheduler_transitions_are_audited(api):
    client, admin = api
    created = create_post(client, admin, slug="transitions")

    published = client.post("/api/content/post/transitions/publish", headers=admin)
    assert published.status_code == 200, published.text
    unpublished = client.post("/api/content/post/transitions/unpublish", headers=admin)
    assert unpublished.status_code == 200, unpublished.text

    publish_row = one_audit(client, admin, action="content.publish", entity_id=created["id"])
    assert publish_row["payload"]["changes"]["status"] == {"old": "draft", "new": "published"}
    unpublish_row = one_audit(client, admin, action="content.unpublish", entity_id=created["id"])
    assert unpublish_row["payload"]["changes"]["status"] == {"old": "published", "new": "draft"}

    restored = client.post("/api/content/post/transitions/versions/1/restore", headers=admin)
    assert restored.status_code == 200, restored.text
    restore_row = one_audit(client, admin, action="content.restore", entity_id=created["id"])
    assert restore_row["payload"]["restored_from_version"] == 1

    past = datetime.now(UTC) - timedelta(seconds=2)
    scheduled = create_post(
        client,
        admin,
        slug="scheduled-audit",
        publish_at=past.isoformat(),
    )
    assert asyncio.run(process_due_content()) == 1
    scheduler_row = one_audit(client, admin, action="content.publish", entity_id=scheduled["id"])
    assert scheduler_row["user_id"] is None
    assert scheduler_row["api_key_id"] is None
    assert scheduler_row["actor_label"] is None
    assert scheduler_row["payload"]["scheduled"] is True


def test_login_success_failure_and_password_change_are_audited_without_passwords(api):
    client, admin = api
    user = create_user(client, admin, username="loginuser", password="first-password")

    failure = login(client, "loginuser@example.com", "wrong-password")
    assert failure.status_code == 401
    failure_rows = audit_items(client, admin, action="auth.login")
    failure_row = next(row for row in failure_rows if row["payload"]["outcome"] == "failure")
    assert failure_row["user_id"] is None
    assert failure_row["payload"]["email"] == "loginuser@example.com"
    assert failure_row["payload"]["reason"] == "invalid_credentials"
    assert failure_row["ip"]

    success = login(client, "loginuser@example.com", "first-password")
    tokens = bearer(success)
    success_row = next(row for row in audit_items(client, admin, action="auth.login") if row["payload"]["outcome"] == "success")
    assert success_row["user_id"] == user["id"]
    assert success_row["entity_id"] == user["id"]

    changed = client.post(
        "/api/auth/change-password",
        headers=tokens,
        json={"current_password": "first-password", "new_password": "second-password"},
    )
    assert changed.status_code == 200, changed.text
    change_row = one_audit(client, admin, action="auth.password_change")
    assert change_row["entity_type"] == "user"
    assert change_row["entity_id"] == user["id"]

    audit_text = client.get("/api/audit-log", headers=admin).text
    assert "first-password" not in audit_text
    assert "second-password" not in audit_text
    assert "wrong-password" not in audit_text


def test_api_key_mutations_are_audited_without_key_or_hash_and_machine_actor_is_linked(api):
    client, admin = api
    response = client.post(
        "/api/api-keys",
        headers=admin,
        json={"name": "machine", "scopes": ["write:content"]},
    )
    assert response.status_code == 201, response.text
    key = response.json()
    key_hash = hashlib.sha256(key["key"].encode()).hexdigest()

    create_row = one_audit(client, admin, action="apikey.create", entity_id=key["id"])
    assert create_row["payload"]["name"] == "machine"
    assert "key" not in create_row["payload"]
    assert "key_hash" not in create_row["payload"]

    machine_headers = {"Authorization": f"Bearer {key['key']}"}
    before_rename = create_post(client, machine_headers, slug="machine-before-rename")
    before_rename_row = one_audit(client, admin, action="content.create", entity_id=before_rename["id"])
    assert before_rename_row["actor_label"] == "API key: machine"

    patched = client.patch(
        f"/api/api-keys/{key['id']}",
        headers=admin,
        json={"name": "machine-renamed"},
    )
    assert patched.status_code == 200, patched.text
    patch_row = one_audit(client, admin, action="apikey.patch", entity_id=key["id"])
    assert patch_row["payload"]["changes"]["name"] == {"old": "machine", "new": "machine-renamed"}

    created = create_post(client, machine_headers, slug="machine-audited")
    machine_row = one_audit(client, admin, action="content.create", entity_id=created["id"])
    assert machine_row["api_key_id"] == key["id"]
    assert machine_row["user_id"] is None
    assert machine_row["actor_label"] == "API key: machine-renamed"
    assert key["key"] not in machine_row["actor_label"]
    assert key_hash not in machine_row["actor_label"]

    # The earlier row keeps the name snapshot from its own write time.
    before_rename_row = one_audit(client, admin, action="content.create", entity_id=before_rename["id"])
    assert before_rename_row["actor_label"] == "API key: machine"

    revoked = client.delete(f"/api/api-keys/{key['id']}", headers=admin)
    assert revoked.status_code == 200, revoked.text
    revoke_row = one_audit(client, admin, action="apikey.revoke", entity_id=key["id"])
    assert revoke_row["payload"]["revoked_at"] is not None

    audit_text = client.get("/api/audit-log", headers=admin).text
    assert key["key"] not in audit_text
    assert key_hash not in audit_text


def test_actor_label_survives_user_deletion(api):
    client, admin = api
    user = create_user(client, admin, username="goneuser")
    tokens = bearer(login(client, "goneuser@example.com", "password123"))
    assert client.get("/api/auth/me", headers=tokens).status_code == 200

    before_delete = one_audit(client, admin, action="auth.login", entity_id=user["id"])
    assert before_delete["actor_label"] == "goneuser@example.com"

    deleted = client.delete(f"/api/admin/users/{user['id']}", headers=admin)
    assert deleted.status_code == 200, deleted.text

    after_delete = one_audit(client, admin, action="auth.login", entity_id=user["id"])
    assert after_delete["actor_label"] == "goneuser@example.com"


def test_audit_filters_and_pagination(api):
    client, admin = api
    first = create_post(client, admin, slug="page-one")
    second = create_post(client, admin, slug="page-two")
    third = create_post(client, admin, slug="page-three")
    admin_id = client.get("/api/auth/me", headers=admin).json()["id"]

    page_one = audit_page(client, admin, action="content.create", page=1, limit=2)
    assert page_one["total"] == 3
    assert page_one["page"] == 1
    assert page_one["limit"] == 2
    assert page_one["pages"] == 2
    assert len(page_one["items"]) == 2
    page_two = audit_page(client, admin, action="content.create", page=2, limit=2)
    assert len(page_two["items"]) == 1

    ordered_ids = [item["entity_id"] for item in page_one["items"] + page_two["items"]]
    assert ordered_ids == [third["id"], second["id"], first["id"]]
    timestamps = [item["created_at"] for item in page_one["items"]]
    assert timestamps == sorted(timestamps, reverse=True)

    filtered = audit_items(
        client,
        admin,
        user_id=admin_id,
        action="content.create",
        entity_type="content",
        entity_id=second["id"],
    )
    assert len(filtered) == 1
    assert filtered[0]["entity_id"] == second["id"]
    empty = audit_items(client, admin, user_id=str(uuid4()))
    assert empty == []


def test_non_admin_cannot_read_audit_log(api):
    client, admin = api
    user = create_user(client, admin, username="plaineditor")
    editor = bearer(login(client, "plaineditor@example.com", "password123"))

    anonymous = client.get("/api/audit-log")
    assert anonymous.status_code == 401
    forbidden = client.get("/api/audit-log", headers=editor)
    assert forbidden.status_code == 403

    key_response = client.post(
        "/api/api-keys",
        headers=admin,
        json={"name": "not-admin", "scopes": ["*"]},
    )
    machine = {"Authorization": f"Bearer {key_response.json()['key']}"}
    assert client.get("/api/audit-log", headers=machine).status_code == 403
    assert user["username"] == "plaineditor"


def test_settings_user_and_content_type_mutations_are_audited(api):
    client, admin = api

    current = client.get("/api/admin/settings", headers=admin).json()
    saved = client.post(
        "/api/admin/settings",
        headers=admin,
        json={**current, "siteName": "Audit Blog"},
    )
    assert saved.status_code == 200, saved.text
    settings_row = one_audit(client, admin, action="settings.update", entity_type="settings")
    assert settings_row["payload"]["siteName"] == "Audit Blog"

    user = create_user(client, admin, username="audituser")
    create_row = one_audit(client, admin, action="user.create", entity_id=user["id"])
    assert create_row["payload"]["username"] == "audituser"
    assert "password" not in create_row["payload"]

    updated = client.patch(
        f"/api/admin/users/{user['id']}",
        headers=admin,
        json={"first_name": "Audited"},
    )
    assert updated.status_code == 200, updated.text
    update_row = one_audit(client, admin, action="user.update", entity_id=user["id"])
    assert update_row["payload"]["changes"]["first_name"] == {"old": None, "new": "Audited"}

    deleted = client.delete(f"/api/admin/users/{user['id']}", headers=admin)
    assert deleted.status_code == 200, deleted.text
    delete_row = one_audit(client, admin, action="user.delete", entity_id=user["id"])
    assert delete_row["payload"]["username"] == "audituser"

    type_payload = {
        "name": "audit_type",
        "label": "Audit Type",
        "fields": [{"name": "title", "type": "text", "label": "Title", "required": True}],
    }
    created_type = client.post("/api/content-types", headers=admin, json=type_payload)
    assert created_type.status_code == 201, created_type.text
    type_id = created_type.json()["id"]
    type_create = one_audit(client, admin, action="content_type.create", entity_id=type_id)
    assert type_create["payload"]["name"] == "audit_type"

    updated_type = client.put(
        "/api/content-types/audit_type",
        headers=admin,
        json={"label": "Renamed Type"},
    )
    assert updated_type.status_code == 200, updated_type.text
    type_update = one_audit(client, admin, action="content_type.update", entity_id=type_id)
    assert type_update["payload"]["changes"]["label"] == {"old": "Audit Type", "new": "Renamed Type"}

    deleted_type = client.delete("/api/content-types/audit_type", headers=admin)
    assert deleted_type.status_code == 204, deleted_type.text
    type_delete = one_audit(client, admin, action="content_type.delete", entity_id=type_id)
    assert type_delete["payload"]["name"] == "audit_type"


def create_locale(client, headers, code="ru", name="Russian", native_name="Russian-native"):
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": code, "name": name, "native_name": native_name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_translation_mutations_are_audited(api):
    client, admin = api
    create_locale(client, admin)
    created_post = create_post(client, admin, slug="translated-post")

    created = client.post(
        "/api/i18n/content/post/translated-post/translations",
        headers=admin,
        json={"locale_code": "ru", "fields": {"title": "Privet", "body": "Tekst"}, "status": "draft"},
    )
    assert created.status_code == 201, created.text
    translation_id = created.json()["id"]

    create_row = one_audit(client, admin, action="translation.create", entity_id=translation_id)
    assert create_row["entity_type"] == "translation"
    assert create_row["payload"]["content_type"] == "post"
    assert create_row["payload"]["slug"] == "translated-post"
    assert create_row["payload"]["locale_code"] == "ru"
    assert create_row["payload"]["status"] == "draft"
    assert create_row["payload"]["progress"] == 100
    assert create_row["payload"]["fields"]["title"] == "Privet"

    updated = client.put(
        f"/api/i18n/content/post/translated-post/translations/ru",
        headers=admin,
        json={"status": "published", "fields": {"title": "Privet2", "body": "Tekst"}},
    )
    assert updated.status_code == 200, updated.text
    update_row = one_audit(client, admin, action="translation.update", entity_id=translation_id)
    assert update_row["entity_type"] == "translation"
    assert update_row["payload"]["status"] == "published"
    assert update_row["payload"]["changes"]["status"] == {"old": "draft", "new": "published"}
    assert update_row["payload"]["changes"]["fields"]["title"] == {"old": "Privet", "new": "Privet2"}

    deleted = client.delete(
        "/api/i18n/content/post/translated-post/translations/ru", headers=admin
    )
    assert deleted.status_code == 204, deleted.text
    delete_row = one_audit(client, admin, action="translation.delete", entity_id=translation_id)
    assert delete_row["entity_type"] == "translation"
    assert delete_row["payload"]["locale_code"] == "ru"
    assert delete_row["payload"]["slug"] == "translated-post"
    # actor attribution: the admin user performed all three mutations
    for row in (create_row, update_row, delete_row):
        assert row["user_id"], row
        assert row["actor_label"] == "admin@example.com"
