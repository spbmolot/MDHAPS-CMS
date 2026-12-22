"""API keys: management, authentication and scope enforcement."""

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.config import get_settings


def create_key(client, headers, scopes, name="test key", **extra):
    payload = {"name": name, "scopes": scopes, **extra}
    response = client.post("/api/api-keys", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def auth_key(key):
    return {"Authorization": f"Bearer {key}"}


def create_draft(client, headers, slug="machine-draft"):
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={"content_type_id": "post", "slug": slug, "fields": {"title": "draft", "body": "draft body"}},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_admin_creates_key_and_secret_is_returned_only_once(api):
    client, admin = api
    created = create_key(client, admin, ["read:content"], name="  integration bot  ")

    assert created["name"] == "integration bot"
    assert created["key"].startswith("mk_live_")
    assert len(created["prefix"]) == 8
    assert created["key"].removeprefix("mk_live_").startswith(created["prefix"])
    assert created["scopes"] == ["read:content"]
    assert "key_hash" not in created

    listed = client.get("/api/api-keys", headers=admin)
    assert listed.status_code == 200
    item = listed.json()["items"][0]
    assert item["id"] == created["id"]
    assert "key" not in item
    assert "key_hash" not in item
    assert created["key"] not in listed.text


def test_bearer_api_key_authenticates_and_reads_drafts(api):
    client, admin = api
    create_draft(client, admin)
    created = create_key(client, admin, ["read:content"])

    assert client.get("/api/content/post/machine-draft").status_code == 404
    response = client.get("/api/content/post/machine-draft", headers=auth_key(created["key"]))
    assert response.status_code == 200
    assert response.json()["slug"] == "machine-draft"


def test_x_api_key_authenticates_and_takes_precedence(api):
    client, admin = api
    create_draft(client, admin)
    created = create_key(client, admin, ["read:content"])

    response = client.get(
        "/api/content/post/machine-draft",
        headers={"X-API-Key": created["key"]},
    )
    assert response.status_code == 200

    # Even with a valid admin JWT in Bearer, an invalid X-API-Key is the credential used.
    response = client.get(
        "/api/content/post/machine-draft",
        headers={**admin, "X-API-Key": "mk_live_invalid"},
    )
    assert response.status_code == 401


def test_read_content_key_cannot_create_content(api):
    client, admin = api
    created = create_key(client, admin, ["read:content"])

    response = client.post(
        "/api/content/post",
        headers=auth_key(created["key"]),
        json={"content_type_id": "post", "slug": "denied"},
    )
    assert response.status_code == 403


def test_write_content_key_creates_content_draft(api):
    client, admin = api
    created = create_key(client, admin, ["write:content"])

    response = client.post(
        "/api/content/post",
        headers=auth_key(created["key"]),
        json={"content_type_id": "post", "slug": "machine-created", "fields": {"title": "machine", "body": "body"}},
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "draft"
    assert response.json()["created_by"] == created["created_by"]


def test_api_key_does_not_open_admin_endpoints(api):
    client, admin = api
    created = create_key(client, admin, ["read:content", "write:content", "*"])

    response = client.get("/api/admin/users", headers=auth_key(created["key"]))
    assert response.status_code == 403
    response = client.get("/api/api-keys", headers=auth_key(created["key"]))
    assert response.status_code == 403


def test_revoked_key_is_rejected(api):
    client, admin = api
    created = create_key(client, admin, ["read:content"])
    create_draft(client, admin)

    revoked = client.delete(f"/api/api-keys/{created['id']}", headers=admin)
    assert revoked.status_code == 200
    assert revoked.json() == {"message": "API key revoked"}

    response = client.get("/api/content/post/machine-draft", headers=auth_key(created["key"]))
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired API key"

    # Revocation is idempotent and the row is still listed.
    assert client.delete(f"/api/api-keys/{created['id']}", headers=admin).status_code == 200
    item = client.get("/api/api-keys", headers=admin).json()["items"][0]
    assert item["revoked_at"] is not None


def mark_key_expired(key_id: str) -> None:
    async def update():
        engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
        async with engine.begin() as conn:
            await conn.execute(
                text("UPDATE api_keys SET expires_at = :expires_at WHERE id = :id"),
                {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1), "id": key_id},
            )
        await engine.dispose()

    asyncio.run(update())


def test_expired_key_is_rejected(api):
    client, admin = api
    expires = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    created = create_key(client, admin, ["read:content"], expires_at=expires)
    mark_key_expired(created["id"])

    response = client.get("/api/content/post", headers=auth_key(created["key"]))
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired API key"


def test_patch_scopes_changes_access(api):
    client, admin = api
    created = create_key(client, admin, ["read:content"])
    payload = {"content_type_id": "post", "slug": "patched-scope", "fields": {"title": "patched", "body": "body"}}

    denied = client.post("/api/content/post", headers=auth_key(created["key"]), json=payload)
    assert denied.status_code == 403

    patched = client.patch(
        f"/api/api-keys/{created['id']}",
        headers=admin,
        json={"scopes": ["read:content", "write:content"]},
    )
    assert patched.status_code == 200
    assert patched.json()["scopes"] == ["read:content", "write:content"]
    assert "key" not in patched.json()
    assert "key_hash" not in patched.json()

    allowed = client.post("/api/content/post", headers=auth_key(created["key"]), json=payload)
    assert allowed.status_code == 201, allowed.text


def test_wildcard_scope_allows_write(api):
    client, admin = api
    created = create_key(client, admin, ["*"])

    response = client.post(
        "/api/content/post",
        headers=auth_key(created["key"]),
        json={"content_type_id": "post", "slug": "wildcard-created", "fields": {"title": "wildcard", "body": "body"}},
    )
    assert response.status_code == 201, response.text


def test_last_used_at_is_written_once_per_minute(api):
    client, admin = api
    create_draft(client, admin)
    created = create_key(client, admin, ["read:content"])
    assert created["last_used_at"] is None

    first = client.get("/api/content/post/machine-draft", headers=auth_key(created["key"]))
    assert first.status_code == 200
    first_item = client.get("/api/api-keys", headers=admin).json()["items"][0]
    assert first_item["last_used_at"] is not None

    second = client.get("/api/content/post/machine-draft", headers=auth_key(created["key"]))
    assert second.status_code == 200
    second_item = client.get("/api/api-keys", headers=admin).json()["items"][0]
    assert second_item["last_used_at"] == first_item["last_used_at"]


def test_key_input_validation(api):
    client, admin = api

    assert client.post(
        "/api/api-keys", headers=admin, json={"name": "x", "scopes": []}
    ).status_code == 422
    assert client.post(
        "/api/api-keys", headers=admin,
        json={"name": "x", "scopes": ["read:content", "read:content"]},
    ).status_code == 422
    assert client.post(
        "/api/api-keys", headers=admin, json={"name": "x", "scopes": ["admin"]}
    ).status_code == 422
    assert client.post(
        "/api/api-keys", headers=admin, json={"name": "   ", "scopes": ["read:content"]}
    ).status_code == 422
    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    assert client.post(
        "/api/api-keys", headers=admin,
        json={"name": "x", "scopes": ["read:content"], "expires_at": past},
    ).status_code == 422


def test_missing_key_patch_and_delete_return_404(api):
    client, admin = api
    assert client.patch(
        "/api/api-keys/missing", headers=admin, json={"name": "x"}
    ).status_code == 404
    assert client.delete("/api/api-keys/missing", headers=admin).status_code == 404


def test_expired_key_can_be_patched_with_unchanged_or_cleared_expiration(api):
    client, admin = api
    expires = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    created = create_key(client, admin, ["read:content"], expires_at=expires)
    mark_key_expired(created["id"])

    stored = client.get("/api/api-keys", headers=admin).json()["items"][0]
    unchanged = client.patch(
        f"/api/api-keys/{created['id']}",
        headers=admin,
        json={"name": "renamed expired key", "expires_at": stored["expires_at"]},
    )
    assert unchanged.status_code == 200, unchanged.text
    assert unchanged.json()["name"] == "renamed expired key"
    assert unchanged.json()["expires_at"] == stored["expires_at"]

    different_past = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    rejected = client.patch(
        f"/api/api-keys/{created['id']}",
        headers=admin,
        json={"expires_at": different_past},
    )
    assert rejected.status_code == 422

    cleared = client.patch(
        f"/api/api-keys/{created['id']}",
        headers=admin,
        json={"expires_at": None},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["expires_at"] is None

    future = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    extended = client.patch(
        f"/api/api-keys/{created['id']}",
        headers=admin,
        json={"expires_at": future},
    )
    assert extended.status_code == 200, extended.text
    assert extended.json()["expires_at"] is not None
