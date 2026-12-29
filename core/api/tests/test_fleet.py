"""Agency-only provisioning and narrow project visibility for client accounts."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.schemas.fleet import NewSite, Run
from app.security.permissions import role_permissions
from app.services import fleet, fleet_ops
from tests.test_api_keys import auth_key, create_key
from tests.test_permissions import as_user, create_role
from tests.test_security import bearer, login

BASE = "/api/fleet"
SITES = BASE + "/sites"
BRAND = BASE + "/brand"
CLIENTS = BASE + "/clients"
ME = "/api/auth/me"
SITE = {"id": "cedar", "name": "Cedar", "template": "studio", "domain": "CEDAR.Example.Org"}
BRANDING = {"name": "Agency", "color": "#AABBCC", "logo_url": "/uploads/2026/agency.webp"}
ARCHIVE = {"created_at": "2026-11-05T12:10:11Z", "size": 2000, "name": "mdhaps-20261105.tar.gz"}


def snapshot(root, site, action):
    return {
        "url": f"http://{site['id']}.localhost:10001",
        "admin_url": f"http://{site['id']}.localhost:10002",
        "health": "ready",
        "backup_count": int(action == "backup"),
        "last_backup_at": ARCHIVE["created_at"] if action == "backup" else None,
        "certificate": {"status": "pending" if site["domain"] else "none"},
        "restart_required": action.startswith("update_"),
        "cms_version": "1.0.0",
        "theme_version": "1.1",
        "plugins_version": "1.2",
        "message": "ready",
        "private": "not-in-response",
    }


@pytest.fixture
def agency(api, tmp_path, monkeypatch):
    root = tmp_path / "console"
    monkeypatch.setattr(get_settings(), "fleet_dir", root)
    monkeypatch.setattr(fleet_ops, "execute", snapshot)
    monkeypatch.setattr(fleet_ops, "backups", lambda root, site_id: [ARCHIVE])
    return api


def account(client, admin, name):
    response = client.post(
        CLIENTS,
        headers=admin,
        json={
            "email": f"{name}@example.com",
            "username": name,
            "password": "password123",
        },
    )
    assert response.status_code == 201, response.text
    assert set(response.json()) == {"id", "username", "email"}
    auth = login(client, name).json()
    assert auth["user"]["permissions"] == []
    assert auth["user"]["fleet"]["manage"] is False
    return response.json()["id"], bearer(auth)


def test_fleet_opt_in_and_agency_identity(agency, monkeypatch):
    client, admin = agency
    assert client.get(BASE).status_code == 401
    assert client.get(BRAND).json()["name"] == "Molotilo Digital"
    assert client.put(BRAND, headers=admin, json=BRANDING).json() == BRANDING
    assert client.get(BRAND).json() == BRANDING
    assert client.get(ME, headers=admin).json()["fleet"] == {"manage": True, "brand": BRANDING}
    assert client.get(BASE, headers=admin).json()["templates"] == ["default", "studio"]
    _, reader = account(client, admin, "client")
    assert client.get(BASE, headers=reader).json()["sites"] == []
    assert client.get(ME, headers=reader).json()["fleet"] == {"manage": False, "brand": BRANDING}
    assert role_permissions("fleet_client", ["users:manage", "content:read"]) == set()
    monkeypatch.setattr(get_settings(), "fleet_dir", None)
    assert client.get(BRAND).json() is None
    for headers in (reader, admin):
        assert client.get(ME, headers=headers).json()["fleet"] is None
        assert client.get(BASE, headers=headers).json()["enabled"] is False
    assert client.get("/api/admin/users", headers=reader).status_code == 403
    assert client.post(SITES, headers=admin, json=SITE).status_code == 404
    with pytest.raises(ValidationError):
        Settings(fleet_dir="relative")
    with pytest.raises(ValidationError):
        Settings(fleet_dir=get_settings().uploads_dir / "private")


def test_only_assigned_projects_no_cross_customer_access(agency):
    client, admin = agency
    a, first = account(client, admin, "first")
    b, second = account(client, admin, "second")
    for slug, members in [("cedar", [a]), ("ash", [b]), ("elm", [])]:
        res = client.post(
            SITES,
            headers=admin,
            json={
                **SITE,
                "id": slug,
                "domain": None,
                "client_ids": members,
            },
        )
        assert res.status_code == 201, res.text
        assert "not-in-response" not in res.text
        assert res.json()["history"][0]["action"] == "provision"

    for member, expected in [(first, "cedar"), (second, "ash")]:
        res = client.get(BASE, headers=member)
        assert "no-store" in res.headers["cache-control"]
        dashboard = res.json()
        assert not dashboard["manage"] and not dashboard["clients"] and not dashboard["templates"]
        assert [s["id"] for s in dashboard["sites"]] == [expected]
        site = dashboard["sites"][0]
        assert not site["client_ids"] and not site["history"] and site["message"] is None
        assert client.get(SITES + "/cedar/backups", headers=member).status_code == 403
        assert client.post(SITES, headers=member, json=SITE).status_code == 403
        assert client.put(BRAND, headers=member, json=BRANDING).status_code == 403
        assert (
            client.post(
                SITES + "/cedar/actions", headers=member, json={"action": "backup"}
            ).status_code
            == 403
        )
        assert (
            client.put(
                SITES + "/cedar/access", headers=member, json={"client_ids": [b]}
            ).status_code
            == 403
        )
        assert client.get("/api/content-types", headers=member).status_code == 403
        assert client.get("/api/editorial", headers=member).status_code == 403
        assert client.get("/api/health/operations", headers=member).status_code == 403
    access = SITES + "/cedar/access"
    assert client.put(access, headers=admin, json={}).status_code == 422
    assert client.put(access, headers=admin, json={"client_ids": ["invalid"]}).status_code == 422
    assert client.put(access, headers=admin, json={"client_ids": [b]}).status_code == 200
    assert not client.get(BASE, headers=first).json()["sites"]
    assert len(client.get(BASE, headers=second).json()["sites"]) == 2
    assert len(client.get(BASE, headers=admin).json()["sites"]) == 3
    assert (
        client.patch(f"/api/admin/users/{b}", headers=admin, json={"is_active": False}).status_code
        == 200
    )
    assert client.get(BASE, headers=second).status_code == 401


def test_api_keys_and_cms_managers_are_not_operators(agency):
    client, admin = agency
    key = auth_key(create_key(client, admin, ["content:read"])["key"])
    role = create_role(client, admin, "custom", ["settings:manage", "users:manage"])
    delegate_id, delegate = as_user(client, admin, "delegate", role)
    for auth in (key, delegate):
        assert client.get(BASE, headers=auth).status_code == 403
        assert client.post(SITES, headers=auth, json=SITE).status_code == 403
    assert client.get(ME, headers=delegate).json()["fleet"] is None
    assert (
        client.post(SITES, headers=admin, json={**SITE, "client_ids": [delegate_id]}).status_code
        == 422
    )


def test_reject_untrusted_inputs_and_enforce_domain_ownership(agency):
    client, admin = agency
    for change in [
        {"template": "../studio"},
        {"id": "NUL"},
        {"id": "con"},
        {"id": "fleet"},
        {"id": "a/b"},
        {"id": "-xyz"},
        {"domain": "127.0.0.1"},
        {"domain": "example.org.."},
        {"domain": "internal.server:9000"},
        {"domain": "https://user:pwd@a.io"},
        {"domain": "domain.test\n{\ninvalid\n}"},
        {"domain": "a.localhost"},
        {"directory": "public"},
        {"command": "hello"},
        {"name": " "},
    ]:
        assert client.post(SITES, headers=admin, json={**SITE, **change}).status_code == 422
    for change in [
        {"color": "red"},
        {"logo_url": "https://external.test/logo.png"},
        {"logo_url": "/uploads/../backup.png"},
        {"logo_url": "/uploads/index.html"},
    ]:
        assert client.put(BRAND, headers=admin, json={**BRANDING, **change}).status_code == 422
    created = client.post(SITES, headers=admin, json=SITE)
    assert created.status_code == 201, created.text
    assert created.json()["domain"] == "cedar.example.org"
    assert client.post(SITES, headers=admin, json=SITE).status_code == 409
    duplicate = {**SITE, "id": "ash", "domain": "cedar.example.org."}
    assert client.post(SITES, headers=admin, json=duplicate).status_code == 409
    url = SITES + "/cedar/actions"
    for request in [
        {"action": "domain"},
        {"action": "other"},
        {"action": "check", "domain": "new.name"},
    ]:
        assert client.post(url, headers=admin, json=request).status_code == 422
    assert client.post(url, headers=admin, json={"action": "provision"}).status_code == 409
    assert (
        client.post(url, headers=admin, json={"action": "domain", "domain": None}).json()["domain"]
        is None
    )
    assert client.post(url, headers=admin, json={"action": "certificate"}).status_code == 409
    assert client.post(SITES, headers=admin, json=duplicate).status_code == 201


def test_failed_provision_can_retry_updates_backups_and_errors(agency, monkeypatch):
    client, admin = agency
    attempts = []

    def fail(root, site, action):
        if action == "create":
            attempts.append(site["provision_id"])
        raise RuntimeError("private data")

    def retry(root, site, action):
        if action == "create":
            attempts.append(site["provision_id"])
        else:
            assert "provision_id" not in site
        return snapshot(root, site, action)

    monkeypatch.setattr(fleet_ops, "execute", fail)
    res = client.post(SITES, headers=admin, json=SITE)
    assert res.status_code == 502
    assert "private data" not in res.text
    site = client.get(BASE, headers=admin).json()["sites"][0]
    assert not site["provisioned"] and site["busy"] is None
    assert not site["history"][0]["ok"]
    assert "private data" not in str(site)

    url = SITES + "/cedar/actions"
    monkeypatch.setattr(fleet_ops, "execute", retry)
    for action in [
        "provision",
        "check",
        "certificate",
        "update_cms",
        "check",
        "update_plugins",
        "check",
        "update_theme",
        "backup",
    ]:
        res = client.post(url, headers=admin, json={"action": action})
        assert res.status_code == 200, res.text
        assert attempts[0] not in res.text
        assert res.json()["restart_required"] == action.startswith("update_")
        if action.startswith("update_"):
            repeat = client.post(url, headers=admin, json={"action": action})
            assert repeat.status_code == 409 and "restart_required" in repeat.text
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert res.json()["backups"] == 1
    assert client.get(SITES + "/cedar/backups", headers=admin).json() == [ARCHIVE]

    monkeypatch.setattr(fleet_ops, "execute", fail)
    assert (
        client.post(
            url,
            headers=admin,
            json={
                "action": "domain",
                "domain": "not-applied.org",
            },
        ).status_code
        == 502
    )
    assert client.get(BASE, headers=admin).json()["sites"][0]["domain"] == "cedar.example.org"
    monkeypatch.setattr(
        fleet_ops,
        "execute",
        lambda *args: {
            **snapshot(*args),
            "url": "https://external.test",
        },
    )
    assert client.post(url, headers=admin, json={"action": "check"}).status_code == 502


def test_parallel_operations_and_recovery(agency, monkeypatch):
    client, admin = agency
    root = get_settings().fleet_dir
    for slug in ("ash", "elm"):
        assert (
            client.post(
                SITES,
                headers=admin,
                json={
                    **SITE,
                    "id": slug,
                    "domain": None,
                },
            ).status_code
            == 201
        )
    started, release = Event(), Event()

    def runner(root, site, action):
        if site["id"] == "ash":
            started.set()
            assert release.wait(10)
        return snapshot(root, site, action)

    monkeypatch.setattr(fleet_ops, "execute", runner)
    change = {"action": "domain", "domain": "new.example.org"}
    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(client.post, SITES + "/ash/actions", headers=admin, json=change)
        try:
            assert started.wait(5)
            assert client.get(BASE, headers=admin).json()["sites"][0]["busy"] == "domain"
            assert (
                client.post(
                    SITES + "/ash/actions", headers=admin, json={"action": "check"}
                ).status_code
                == 409
            )
            assert (
                client.post(SITES + "/elm/actions", headers=admin, json=change).status_code == 409
            )
            assert (
                client.post(
                    SITES + "/elm/actions", headers=admin, json={"action": "backup"}
                ).status_code
                == 200
            )
        finally:
            release.set()
        assert pending.result().status_code == 200
    # Simulate a process exiting after reservation without a chance to finish.
    with fleet._registry(root) as db:
        fleet._reserve(db, "cedar", Run(action="provision"), NewSite(**SITE))
    site = next(s for s in client.get(BASE, headers=admin).json()["sites"] if s["id"] == "cedar")
    assert site["busy"] is None and site["history"][0]["message"] == "interrupted"
