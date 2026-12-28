"""Access control, login throttling, token revocation and other security guards."""

import secrets

import fakeredis
import pytest
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import ValidationError

import app.security.auth as auth
import app.security.login_throttle as login_throttle
import app.security.rate_limit as rate_limit
from app.config import Settings, get_settings
from app.main import create_application


@pytest.fixture
def secure_api(api):
    """The api fixture (in-memory Redis via conftest), named for readability here."""
    return api


def roles(client, headers):
    items = client.get("/api/admin/roles", headers=headers).json()["items"]
    return {r["name"]: r["id"] for r in items}


def ensure_roles(client, headers):
    for name in ("admin", "editor", "contributor"):
        client.post("/api/admin/roles", headers=headers, json={"name": name})
    return roles(client, headers)


def add_user(
    client: TestClient,
    headers: dict[str, str],
    name: str,
    role_id: str,
    password: str = "password123",
) -> str:
    response = client.post(
        "/api/admin/users",
        headers=headers,
        json={"email": f"{name}@example.com", "username": name,
              "password": password, "role_id": role_id},
    )
    assert response.status_code == 200, response.text
    user_id: str = response.json()["id"]
    return user_id


def login(client: TestClient, name: str, password: str = "password123") -> Response:
    return client.post(
        "/api/auth/login", json={"email": f"{name}@example.com", "password": password}
    )


def bearer(tokens: dict[str, str]) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


# --- role hierarchy -----------------------------------------------------------

def test_admin_cannot_create_or_promote_super_admin(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "boss", ids["admin"])
    boss = bearer(login(client, "boss").json())

    create = client.post("/api/admin/users", headers=boss, json={
        "email": "evil@example.com", "username": "evil",
        "password": "password123", "role_id": ids["super_admin"]})
    assert create.status_code == 403

    editor_id = add_user(client, root, "ed", ids["editor"])
    promote = client.patch(f"/api/admin/users/{editor_id}", headers=boss,
                           json={"role_id": ids["super_admin"]})
    assert promote.status_code == 403


def test_admin_cannot_touch_super_admin(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "boss", ids["admin"])
    other_root = add_user(client, root, "root2", ids["super_admin"])
    boss = bearer(login(client, "boss").json())

    assert client.patch(f"/api/admin/users/{other_root}", headers=boss,
                        json={"is_active": False}).status_code == 403
    assert client.delete(f"/api/admin/users/{other_root}", headers=boss).status_code == 403


def test_super_admin_can_manage_super_admins_but_not_remove_self(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    other_root = add_user(client, root, "root2", ids["super_admin"])
    me = client.get("/api/auth/me", headers=root).json()["id"]

    assert client.delete(f"/api/admin/users/{me}", headers=root).status_code == 403
    assert client.patch(f"/api/admin/users/{me}", headers=root,
                        json={"is_active": False}).status_code == 403
    assert client.delete(f"/api/admin/users/{other_root}", headers=root).status_code == 200


# --- content and media permissions -------------------------------------------

def test_contributor_cannot_publish_or_edit_others(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "writer", ids["contributor"])
    writer = bearer(login(client, "writer").json())

    published = client.post("/api/content/post", headers=writer, json={
        "content_type_id": "post", "slug": "p1", "status": "published"})
    assert published.status_code == 403

    assert client.post("/api/content/post", headers=writer, json={
        "content_type_id": "post", "slug": "mine", "fields": {"title": "mine", "body": "body"}}).status_code == 201
    assert client.put("/api/content/post/mine", headers=writer,
                      json={"fields": {"title": "ok"}}).status_code == 200

    client.post("/api/content/post", headers=root, json={
        "content_type_id": "post", "slug": "theirs", "fields": {"title": "theirs", "body": "body"}})
    assert client.put("/api/content/post/theirs", headers=writer,
                      json={"fields": {"title": "x"}}).status_code == 403

    client.post("/api/content/post/mine/publish", headers=root)
    assert client.put("/api/content/post/mine", headers=writer,
                      json={"fields": {"title": "sneaky"}}).status_code == 403


def test_contributor_cannot_delete_others_media(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "writer", ids["contributor"])
    writer = bearer(login(client, "writer").json())
    media = client.post("/api/media/upload", headers=root, files={
        "file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")}).json()

    assert client.delete(f"/api/media/{media['id']}", headers=writer).status_code == 403
    assert client.put(f"/api/media/{media['id']}", headers=writer,
                      json={"alt_text": "x"}).status_code == 403


# --- login throttling ---------------------------------------------------------

def test_login_is_throttled_after_repeated_failures(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "victim", ids["editor"])
    add_user(client, root, "other", ids["editor"])

    for _ in range(5):
        assert login(client, "victim", "wrong-password").status_code == 401

    blocked = login(client, "victim")  # even the right password
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0

    # another account from the same client is not locked by this
    assert login(client, "other").status_code == 200


def test_successful_login_resets_failures(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "user", ids["editor"])

    for _ in range(4):
        login(client, "user", "wrong-password")
    assert login(client, "user").status_code == 200
    for _ in range(4):
        assert login(client, "user", "wrong-password").status_code == 401
    assert login(client, "user").status_code == 200


def test_unknown_email_gets_the_same_answer(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "user", ids["editor"])

    unknown = login(client, "nobody", "whatever")
    wrong = login(client, "user", "wrong-password")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


# --- tokens -------------------------------------------------------------------

def test_refresh_token_is_single_use(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "user", ids["editor"])
    tokens = login(client, "user").json()

    first = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert first.status_code == 200
    again = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert again.status_code == 401

    rotated = first.json()["refresh_token"]
    assert client.post("/api/auth/refresh", json={"refresh_token": rotated}).status_code == 200


def test_logout_revokes_access_and_refresh_tokens(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "user", ids["editor"])
    tokens = login(client, "user").json()

    out = client.post("/api/auth/logout", headers=bearer(tokens),
                      json={"refresh_token": tokens["refresh_token"]})
    assert out.status_code == 200

    assert client.get("/api/auth/me", headers=bearer(tokens)).status_code == 401
    assert client.post("/api/auth/refresh",
                       json={"refresh_token": tokens["refresh_token"]}).status_code == 401



def test_admin_keeps_working_while_redis_is_down(secure_api, monkeypatch):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "user", ids["editor"])
    tokens = login(client, "user").json()

    down = fakeredis.FakeServer()
    down.connected = False

    def dead_redis(*args, **kwargs):
        return fakeredis.FakeAsyncRedis(server=down, decode_responses=True)

    monkeypatch.setattr(auth, "_get_redis_client", dead_redis)
    monkeypatch.setattr(login_throttle, "get_redis", dead_redis)

    # signing in and using the access token still work
    assert login(client, "user").status_code == 200
    assert client.get("/api/auth/me", headers=bearer(tokens)).status_code == 200
    # single use can't be enforced, so refresh is refused (the admin signs in again)
    refresh = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh.status_code == 503
    # logging out does not fail
    assert client.post("/api/auth/logout", headers=bearer(tokens)).status_code == 200
    # a password change is refused rather than leaving old sessions valid
    changed = client.post("/api/auth/change-password", headers=bearer(tokens),
                          json={"current_password": "password123", "new_password": "brand-new-pass"})
    assert changed.status_code == 503
    assert login(client, "user").status_code == 200

def test_passwords_hashed_by_passlib_still_verify():
    # Synthetic fixture from passlib.hash.bcrypt.using(rounds=10).hash(password).
    password = "legacy-test-fixture"
    legacy = "$2b$10$XIg1VUBVBI/oYfZ2H/6uF.VBeyQJUfedcKUkxB33tiaPBAzAEBLhO"
    assert auth.verify_password(password, legacy)
    assert not auth.verify_password("wrong", legacy)
    assert not auth.verify_password(password, "not-a-bcrypt-hash")



# --- rate limiting -------------------------------------------------------------

def from_ip(app, ip):
    """The app as seen from another client address (TestClient always uses "testclient")."""
    async def wrapped(scope, receive, send):
        if scope["type"] == "http":
            scope = {**scope, "client": (ip, 40000)}
        await app(scope, receive, send)
    return wrapped


@pytest.fixture
def limited_app(monkeypatch):
    """The API with a limit of 3 requests per window and an in-memory Redis.

    The requests below are unauthenticated (401): only "limited or not" matters.
    """
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "3")
    get_settings.cache_clear()
    server = fakeredis.FakeServer()
    monkeypatch.setattr(rate_limit, "get_redis",
                        lambda: fakeredis.FakeAsyncRedis(server=server, decode_responses=True))
    yield create_application(), server
    get_settings.cache_clear()


def test_api_requests_are_rate_limited_per_ip(limited_app):
    app, _ = limited_app
    client = TestClient(from_ip(app, "203.0.113.5"))
    for _ in range(3):
        assert client.get("/api/content-types").status_code != 429

    limited = client.get("/api/content-types", headers={"Origin": "http://localhost:3011"})
    assert limited.status_code == 429
    assert 1 <= int(limited.headers["Retry-After"]) <= 60
    # CORS headers are kept, so the admin can read the answer
    assert limited.headers["access-control-allow-origin"] == "http://localhost:3011"

    # health checks, uploaded files and other clients are not affected
    assert client.get("/api/health").status_code == 200
    assert client.get("/uploads/missing.png").status_code == 404
    assert TestClient(from_ip(app, "203.0.113.6")).get("/api/content-types").status_code != 429


def test_loopback_is_not_rate_limited(limited_app):
    # the theme renders pages on the server and calls the API from 127.0.0.1
    app, _ = limited_app
    client = TestClient(from_ip(app, "127.0.0.1"))
    for _ in range(5):
        assert client.get("/api/content-types").status_code != 429


def test_rate_limit_is_skipped_while_redis_is_down(limited_app):
    app, server = limited_app
    server.connected = False
    client = TestClient(from_ip(app, "203.0.113.5"))
    for _ in range(5):
        assert client.get("/api/content-types").status_code != 429

# --- configuration and error handling ----------------------------------------

def test_production_rejects_placeholder_secrets():
    common = {"environment": "production", "cors_methods": ["GET"], "cors_headers": ["Authorization"]}
    with pytest.raises(ValidationError):
        Settings(secret_key="example-" + secrets.token_hex(32),
                 jwt_secret_key=secrets.token_hex(32), **common)
    Settings(secret_key=secrets.token_hex(32), jwt_secret_key=secrets.token_hex(32), **common)



def test_list_settings_accept_comma_separated_env(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://a.example, https://b.example")
    monkeypatch.setenv("ALLOWED_HOSTS", "*")
    monkeypatch.setenv("CORS_METHODS", '["GET", "POST"]')
    settings = Settings()
    assert settings.cors_origins == ["https://a.example", "https://b.example"]
    assert settings.allowed_hosts == ["*"]
    assert settings.cors_methods == ["GET", "POST"]


def test_production_accepts_default_cors_lists():
    settings = Settings(environment="production", secret_key=secrets.token_hex(32), jwt_secret_key=secrets.token_hex(32))
    assert "*" not in settings.cors_methods and "*" not in settings.cors_headers
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key=secrets.token_hex(32), jwt_secret_key=secrets.token_hex(32),
                 cors_origins=["*"])

def test_unhandled_errors_do_not_leak_details():
    app = create_application()

    @app.get("/boom")
    async def boom():
        raise KeyError("secret internals")

    response = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:6379/",
    "http://169.254.169.254/latest/meta-data/",
    "http://10.0.0.5/hook",
    "http://[::1]/hook",
])
def test_webhooks_to_internal_addresses_are_refused(secure_api, monkeypatch, url):
    client, root = secure_api
    monkeypatch.setattr(get_settings(), "webhooks_allow_private_networks", False)

    response = client.post("/api/webhooks", headers=root,
                           json={"url": url, "events": ["content.created"]})
    assert response.status_code == 400


def test_webhooks_to_public_addresses_are_allowed(secure_api, monkeypatch):
    client, root = secure_api
    monkeypatch.setattr(get_settings(), "webhooks_allow_private_networks", False)

    response = client.post("/api/webhooks", headers=root,
                           json={"url": "http://93.184.215.14/hook", "events": ["content.created"]})
    assert response.status_code == 201


def test_expired_token_is_rejected_not_treated_as_anonymous(secure_api):
    client, root = secure_api
    client.post("/api/content/post", headers=root, json={"content_type_id": "post", "slug": "draft", "fields": {"title": "draft", "body": "body"}})

    anonymous = client.get("/api/content/post")
    assert anonymous.status_code == 200 and anonymous.json()["items"] == []

    stale = client.get("/api/content/post", headers={"Authorization": "Bearer expired.token"})
    assert stale.status_code == 401


# --- password change ----------------------------------------------------------

def test_password_change_ends_other_sessions(secure_api):
    client, root = secure_api
    ids = ensure_roles(client, root)
    add_user(client, root, "user", ids["editor"])
    other_device = login(client, "user").json()
    this_device = login(client, "user").json()

    wrong = client.post("/api/auth/change-password", headers=bearer(this_device),
                        json={"current_password": "nope-nope", "new_password": "brand-new-pass"})
    assert wrong.status_code == 400

    changed = client.post("/api/auth/change-password", headers=bearer(this_device),
                          json={"current_password": "password123", "new_password": "brand-new-pass"})
    assert changed.status_code == 200
    new_tokens = changed.json()

    # tokens issued before the change are dead, on every device
    assert client.get("/api/auth/me", headers=bearer(other_device)).status_code == 401
    assert client.post("/api/auth/refresh",
                       json={"refresh_token": other_device["refresh_token"]}).status_code == 401
    # the pair returned by the change keeps this session alive
    assert client.get("/api/auth/me", headers=bearer(new_tokens)).status_code == 200

    assert login(client, "user").status_code == 401
    assert login(client, "user", "brand-new-pass").status_code == 200


# --- site settings ------------------------------------------------------------

def test_site_settings_are_persisted(secure_api):
    client, root = secure_api
    current = client.get("/api/admin/settings", headers=root).json()

    saved = client.post("/api/admin/settings", headers=root,
                        json={**current, "siteName": "My Blog", "postsPerPage": 25})
    assert saved.status_code == 200

    again = client.get("/api/admin/settings", headers=root).json()
    assert again["siteName"] == "My Blog" and again["postsPerPage"] == 25

    invalid = client.post("/api/admin/settings", headers=root, json={**current, "postsPerPage": 0})
    assert invalid.status_code == 422


def test_content_slug_format_is_validated_on_create_and_update(secure_api):
    client, root = secure_api
    invalid_slugs = ["bad/slug", "bad slug", "Bad-Slug", "-bad-slug", "bad-slug-"]

    for index, slug in enumerate(invalid_slugs):
        response = client.post(
            "/api/content/post",
            headers=root,
            json={
                "content_type_id": "post",
                "slug": slug,
                "fields": {"title": f"Title {index}", "body": "Body"},
            },
        )
        assert response.status_code == 422, (slug, response.text)

    created = client.post(
        "/api/content/post",
        headers=root,
        json={
            "content_type_id": "post",
            "slug": "valid-slug-1",
            "fields": {"title": "Title", "body": "Body"},
        },
    )
    assert created.status_code == 201, created.text

    for slug in invalid_slugs:
        response = client.put(
            "/api/content/post/valid-slug-1",
            headers=root,
            json={"slug": slug},
        )
        assert response.status_code == 422, (slug, response.text)

    renamed = client.put(
        "/api/content/post/valid-slug-1",
        headers=root,
        json={"slug": "valid-slug-2"},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["slug"] == "valid-slug-2"
