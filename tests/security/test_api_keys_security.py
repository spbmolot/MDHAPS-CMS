"""Security regression tests for machine API keys.

API keys may only use explicitly enabled machine scopes. Monitoring requires
its own read grant, and even a wildcard key cannot manage the site.
"""

import secrets

import fakeredis

from app.config import get_settings
from app.security import auth
from seed_consts import ROLE_EDITOR, ROOT_PASSWORD


def create_key(client, root_headers, scopes):
    response = client.post(
        "/api/api-keys",
        headers=root_headers,
        json={"name": "security regression", "scopes": scopes},
    )
    assert response.status_code == 201, response.text
    return response.json()


def bearer(key):
    return {"Authorization": f"Bearer {key}"}


def test_operations_key_has_no_content_or_administrative_access(client, root_headers):
    path = "/api/health/operations"
    scoped = create_key(client, root_headers, ["operations:read"])
    monitor = {"X-API-Key": scoped["key"]}
    wildcard = create_key(client, root_headers, ["*"])
    assert client.get(path, headers=bearer(wildcard["key"])).status_code == 403
    assert client.get(path, headers=monitor).status_code == 200
    assert client.post(path + "/retry", headers=monitor).status_code == 403
    assert client.post(path + "/reindex", headers=monitor).status_code == 403
    assert client.get("/api/admin/users", headers=monitor).status_code == 403
    assert client.get("/api/auth/me", headers=monitor).status_code == 403
    assert client.post("/api/content/post", headers=monitor, json={
        "slug": "forbidden", "fields": {"title": "No", "body": "No"},
    }).status_code == 403
    assert client.delete(f"/api/api-keys/{scoped['id']}", headers=root_headers).status_code == 200
    assert client.get(path, headers=monitor).status_code == 401


def test_production_rejects_user_and_machine_writes_without_session_control(client, root_headers, monkeypatch):
    editor = create_key(client, root_headers, ["content:publish", "content:delete"])
    url = "/api/content/post/preserve"
    created = client.post("/api/content/post", headers=root_headers, json={
        "slug": "preserve", "fields": {"title": "Public", "body": "Article"}, "status": "published",
    })
    assert created.status_code == 201, created.text
    monkeypatch.setattr(get_settings(), "environment", "production")
    down = fakeredis.FakeServer()
    down.connected = False
    with monkeypatch.context() as outage:
        outage.setattr(
            auth, "_get_redis_client",
            lambda url: fakeredis.FakeAsyncRedis(server=down, decode_responses=True),
        )
        for headers in (root_headers, bearer(editor["key"]), {"X-API-Key": editor["key"]}):
            assert client.delete(url, headers=headers).status_code == 503
            assert client.put(url, headers=headers, json={"fields": {"title": "Denied"}}).status_code == 503
        assert client.get(url).json()["fields"]["title"] == "Public"
    # Same key is authorized after the store recovers.
    assert client.delete(url, headers=bearer(editor["key"])).status_code == 204


def test_api_key_cannot_manage_users_roles_or_api_keys_even_with_wildcard(
    client, root_headers
):
    created = create_key(client, root_headers, ["*"])
    headers = bearer(created["key"])

    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.post(
        "/api/admin/users",
        headers=headers,
        json={
            "email": "machine-admin@example.com",
            "username": "machineadmin",
            "password": secrets.token_urlsafe(24),
            "role_id": ROLE_EDITOR,
        },
    ).status_code == 403
    assert client.post(
        "/api/admin/roles", headers=headers, json={"name": "machine-role"}
    ).status_code == 403

    # API key management itself is human-admin-only, including the key's own row.
    assert client.get("/api/api-keys", headers=headers).status_code == 403
    assert client.post(
        "/api/api-keys", headers=headers,
        json={"name": "escalated", "scopes": ["*"]},
    ).status_code == 403
    assert client.patch(
        f"/api/api-keys/{created['id']}", headers=headers, json={"name": "renamed"}
    ).status_code == 403
    assert client.delete(f"/api/api-keys/{created['id']}", headers=headers).status_code == 403


def test_read_only_machine_key_cannot_modify_foreign_content_or_media(
    client, root_headers
):
    content = client.post(
        "/api/content/post",
        headers=root_headers,
        json={"content_type_id": "post", "slug": "root-content", "fields": {"title": "root", "body": "body"}},
    )
    assert content.status_code == 201, content.text

    media = client.post(
        "/api/media/upload",
        headers=root_headers,
        files={"file": ("root.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert media.status_code == 201, media.text
    media_id = media.json()["id"]

    created = create_key(client, root_headers, ["read:content", "read:media"])
    headers = bearer(created["key"])

    assert client.put(
        "/api/content/post/root-content", headers=headers,
        json={"fields": {"title": "changed by machine"}},
    ).status_code == 403
    assert client.delete("/api/content/post/root-content", headers=headers).status_code == 403
    assert client.put(
        f"/api/media/{media_id}", headers=headers, json={"alt_text": "changed"}
    ).status_code == 403
    assert client.delete(f"/api/media/{media_id}", headers=headers).status_code == 403

def test_api_key_cannot_use_user_session_endpoints_even_with_wildcard(
    client, root_headers
):
    created = create_key(client, root_headers, ["*"])
    headers = bearer(created["key"])

    assert client.get("/api/auth/me", headers=headers).status_code == 403
    assert client.post("/api/auth/logout", headers=headers, json={}).status_code == 403
    assert client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": ROOT_PASSWORD, "new_password": secrets.token_urlsafe(24)},
    ).status_code == 403
