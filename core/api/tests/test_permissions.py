"""Live, granular authorization through the HTTP API and the shared policy."""

import json
import sqlite3
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from alembic import command
from app.db.init_db import _alembic_config
from app.security.permissions import PERMISSIONS, SYSTEM_ROLES, role_permissions
from tests.test_api_keys import auth_key, create_key
from tests.test_graphql_content import create_content, graphql
from tests.test_security import add_user, bearer, ensure_roles, login

ROLES = "/api/admin/roles"
USERS = "/api/admin/users"
KEYS = "/api/api-keys"
POST = "/api/content/post"


def create_role(client: TestClient, admin: dict[str, str], name: str, grants: list[str]) -> str:
    response = client.post(ROLES, headers=admin, json={"name": name, "permissions": grants})
    assert response.status_code == 200, response.text
    role_id: str = response.json()["id"]
    return role_id


def as_user(
    client: TestClient, admin: dict[str, str], name: str, role_id: str
) -> tuple[str, dict[str, str]]:
    uid = add_user(client, admin, name, role_id)
    result = login(client, name)
    assert result.status_code == 200, result.text
    headers = bearer(result.json())
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["permissions"] == result.json()["user"]["permissions"]
    return uid, headers


def test_custom_role_crud_catalog_and_audit(api):
    client, admin = api
    catalog = client.get(ROLES, headers=admin).json()
    assert set(catalog["available_permissions"]) == set(catalog["grantable_permissions"]) == set(PERMISSIONS)
    assert "media:read" in catalog["implied_permissions"]["media:write"]
    assert "content:publish" not in catalog["implied_permissions"]["content:write"]
    for permissions in (["*"], ["content:*"], ["unknown"], ["media:read"] * 2):
        assert client.post(
            ROLES, headers=admin, json={"name": "invalid", "permissions": permissions}
        ).status_code == 422
    role = create_role(client, admin, "desk", ["analytics:read"])
    url = f"{ROLES}/{role}"
    result = client.patch(url, headers=admin, json={"description": "Desk"})
    assert result.status_code == 200 and result.json()["permissions"] == ["analytics:read"]
    assert client.patch(url, headers=admin, json={"name": "admin"}).status_code == 422
    assert client.patch(url, headers=admin, json={"permissions": ["*"]}).status_code == 422
    assert client.delete(url, headers=admin).status_code == 200
    assert client.delete(url, headers=admin).status_code == 404
    actions = client.get("/api/audit-log", headers=admin).json()["items"]
    assert {x["action"] for x in actions if x["entity_id"] == role} == {
        "role.create", "role.update", "role.delete",
    }


def test_permissions_refresh_without_new_token_in_rest_and_graphql(api):
    client, admin = api
    create_content(client, admin, "draft", status="draft")
    role = create_role(client, admin, "proofing", ["content:read"])
    uid, user = as_user(client, admin, "reader", role)
    query = '{ post(slug: "draft") { slug } }'
    assert graphql(client, query, user)["data"]["post"] == {"slug": "draft"}
    assert client.get(f"{POST}/draft", headers=user).status_code == 200
    assert client.get(f"{POST}/draft/versions", headers=user).status_code == 200
    assert client.get("/api/content-types", headers=user).status_code == 200
    assert client.post(f"{POST}/draft/preview-token", headers=user).status_code == 403
    assert client.post(f"{POST}/draft/publish", headers=user).status_code == 403
    assert client.get("/api/media", headers=user).status_code == 403
    assert client.get(ROLES, headers=user).status_code == 403
    assert client.delete(f"{ROLES}/{role}", headers=admin).status_code == 409
    assert client.patch(
        f"{ROLES}/{role}", headers=admin, json={"permissions": ["analytics:read"]}
    ).status_code == 200
    assert graphql(client, query, user)["data"]["post"] is None
    assert client.get(f"{POST}/draft", headers=user).status_code == 404
    assert client.get(f"{POST}/draft/versions", headers=user).status_code == 403
    assert client.get("/api/analytics/summary", headers=user).status_code == 200
    assert client.get("/api/auth/me", headers=user).json()["permissions"] == ["analytics:read"]
    restricted = create_role(client, admin, "no-access", [])
    assert client.patch(f"{USERS}/{uid}", headers=admin, json={"role_id": restricted}).status_code == 200
    assert client.get("/api/analytics/summary", headers=user).status_code == 403
    assert client.delete(f"{ROLES}/{role}", headers=admin).status_code == 200
    assert client.patch(f"{USERS}/{uid}", headers=admin, json={"is_active": False}).status_code == 200
    assert client.get("/api/auth/me", headers=user).status_code == 401
    assert client.post("/api/graphql", headers=user, json={"query": query}).status_code == 401


def test_own_and_any_drafts_cannot_publish_or_schedule(api):
    client, admin = api
    role = create_role(client, admin, "writing", ["content:write:own"])
    _, user = as_user(client, admin, "writer", role)
    create_content(client, admin, "published")
    create_content(client, admin, "other", status="draft")
    create_content(client, user, "mine", status="draft")
    fields = {"title": "edited", "body": "body"}
    later = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    assert client.put(f"{POST}/mine", headers=user, json={"fields": fields}).status_code == 200
    assert client.put(f"{POST}/other", headers=user, json={"fields": fields}).status_code == 403
    assert client.post(
        POST, headers=user, json={"slug": "future", "fields": fields, "publish_at": later}
    ).status_code == 403
    assert client.put(f"{POST}/mine", headers=user, json={"publish_at": later}).status_code == 403
    assert client.patch(
        f"{ROLES}/{role}", headers=admin, json={"permissions": ["content:write"]}
    ).status_code == 200
    assert client.put(f"{POST}/other", headers=user, json={"fields": fields}).status_code == 200
    assert client.put(f"{POST}/published", headers=user, json={"fields": fields}).status_code == 403
    assert client.delete(f"{POST}/other", headers=user).status_code == 403
    assert client.put(f"{POST}/other", headers=admin, json={"publish_at": later}).status_code == 200
    assert client.put(f"{POST}/other", headers=user, json={"fields": fields}).status_code == 403
    restore = f"{POST}/other/versions/1/restore"
    assert client.post(restore, headers=user).status_code == 403
    assert client.patch(
        f"{ROLES}/{role}", headers=admin, json={"permissions": ["content:publish"]}
    ).status_code == 200
    assert client.post(restore, headers=user).status_code == 200
    assert client.post(f"{POST}/mine/publish", headers=user).status_code == 200
    assert client.delete(f"{POST}/mine", headers=user).status_code == 403


def test_delegated_roles_and_user_management_cannot_escalate(api):
    client, admin = api
    builtins = ensure_roles(client, admin)
    manager = create_role(client, admin, "desk", ["users:manage", "roles:manage", "media:write"])
    elevated = create_role(client, admin, "elevated", ["content:publish"])
    _, user = as_user(client, admin, "manager", manager)
    higher_user = add_user(client, admin, "publisher", elevated)
    owned = create_role(client, user, "assets", ["media:read"])
    target = add_user(client, user, "assistant", owned)
    catalog = client.get(ROLES, headers=user).json()
    assert set(catalog["grantable_permissions"]) == {
        "users:manage", "roles:manage", "media:read", "media:write:own", "media:write",
    }
    assert {x["id"] for x in catalog["items"] if x["manageable"]} == {owned, manager}
    for restricted in [manager, elevated, *builtins.values()]:
        url = f"{ROLES}/{restricted}"
        assert client.patch(url, headers=user, json={"permissions": []}).status_code == 403
        assert client.delete(url, headers=user).status_code == 403
    for restricted in builtins.values():
        assert client.patch(f"{ROLES}/{restricted}", headers=admin, json={"permissions": []}).status_code == 403
    assert client.post(
        ROLES, headers=user, json={"name": "control", "permissions": ["content:publish"]}
    ).status_code == 403
    assert client.patch(
        f"{ROLES}/{owned}", headers=user, json={"permissions": ["content:publish"]}
    ).status_code == 403
    assert client.patch(f"{USERS}/{target}", headers=user, json={"role_id": elevated}).status_code == 403
    assert client.delete(f"{USERS}/{higher_user}", headers=user).status_code == 403
    assert client.patch(f"{USERS}/{higher_user}", headers=user, json={"role_id": owned}).status_code == 403
    assert client.delete(f"{USERS}/{target}", headers=user).status_code == 200


def test_key_uses_shared_grants_and_loses_access_with_issuer(api):
    client, admin = api
    role = create_role(client, admin, "issuer", ["api_keys:manage", "content:write"])
    _, user = as_user(client, admin, "integration", role)
    grants = client.get(KEYS, headers=user).json()["grantable_scopes"]
    assert "content:write" in grants and "content:publish" not in grants
    assert "write:content" not in grants and "*" not in grants
    for scope in ["write:content", "content:publish", "*"]:
        response = client.post(KEYS, headers=user, json={"name": "key", "scopes": [scope]})
        assert response.status_code == 403
    for scope in ["users:manage", "api_keys:manage", "content:write:own"]:
        response = client.post(KEYS, headers=admin, json={"name": "key", "scopes": [scope]})
        assert response.status_code == 422
    privileged = create_key(client, admin, ["*"])
    assert client.delete(f"{KEYS}/{privileged['id']}", headers=user).status_code == 403
    key = create_key(client, user, ["content:write"])
    assert client.patch(
        f"{KEYS}/{key['id']}", headers=user, json={"scopes": ["write:content"]}
    ).status_code == 403
    # A different manager cannot grant more than the key's original issuer.
    assert client.patch(
        f"{KEYS}/{key['id']}", headers=admin,
        json={"name": "must not persist", "scopes": ["content:publish"]},
    ).status_code == 403
    stored = next(row for row in client.get(KEYS, headers=admin).json()["items"] if row["id"] == key["id"])
    assert stored["name"] == key["name"]
    assert stored["scopes"] == ["content:write"]
    machine = auth_key(key["key"])
    create_content(client, machine, "automated", status="draft")
    assert client.get(f"{POST}/automated", headers=machine).status_code == 200
    assert client.post(f"{POST}/automated/publish", headers=machine).status_code == 403
    assert client.get("/api/auth/me", headers=machine).status_code == 403
    assert client.patch(
        f"{KEYS}/{key['id']}", headers=admin, json={"scopes": ["content:read"]}
    ).status_code == 200
    assert client.get(f"{POST}/automated", headers=machine).status_code == 200
    assert client.put(f"{POST}/automated", headers=machine, json={"fields": {}}).status_code == 403
    assert client.get(ROLES, headers=auth_key(privileged["key"])).status_code == 403
    assert client.patch(
        f"{ROLES}/{role}", headers=admin, json={"permissions": ["api_keys:manage"]}
    ).status_code == 200
    assert client.get(f"{POST}/automated", headers=machine).status_code == 401


def test_migration_013_replaces_only_system_grants(tmp_path):
    path = tmp_path / "roles.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{path}")
    command.upgrade(cfg, "012")
    custom = ["media:read", "migration:preserved", "*"]
    with sqlite3.connect(path) as db:
        db.executemany(
            "INSERT INTO roles (id, name, permissions) VALUES (?, ?, ?)",
            [(name, name, "[]") for name in SYSTEM_ROLES] + [("custom", "custom", json.dumps(custom))],
        )
    for attempt in range(2):
        command.upgrade(cfg, "013")
        with sqlite3.connect(path) as db:
            grants = {name: json.loads(row) for name, row in db.execute("SELECT id, permissions FROM roles")}
        later_grants = {"translations:publish", "forms:manage", "leads:manage"}
        historical = {name: [p for p in permissions if p not in later_grants]
                      for name, permissions in SYSTEM_ROLES.items()}
        assert grants == {**historical, "custom": custom}
        assert role_permissions("custom", grants["custom"]) == {"media:read"}
        if not attempt:
            command.downgrade(cfg, "012")
    with sqlite3.connect(path) as db:
        for name, rights in [("translator", ["translations:write"]),
                             ("publisher", ["content:publish", "translations:write"])]:
            db.execute("INSERT INTO roles (id,name,permissions) VALUES (?,?,?)",(name,name,json.dumps(rights)))
    command.upgrade(cfg, "018")
    with sqlite3.connect(path) as db:
        migrated = {name: json.loads(row) for name,row in db.execute("SELECT id,permissions FROM roles")}
    for role, permissions in SYSTEM_ROLES.items():
        assert set(migrated[role]) == set(permissions) - {"forms:manage", "leads:manage"}
    assert migrated["custom"] == custom
    assert migrated["translator"] == ["translations:write"]
    assert "translations:publish" in migrated["publisher"]
    command.upgrade(cfg, "head")
    with sqlite3.connect(path) as db:
        latest = {name: json.loads(row) for name, row in db.execute("SELECT id,permissions FROM roles")}
    assert latest == {**migrated, "admin": [*migrated["admin"], "forms:manage", "leads:manage"]}
    assert set(latest["admin"]) == set(SYSTEM_ROLES["admin"])
