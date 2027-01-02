"""Readiness, revocation, expiry and server-side browser sessions on an isolated Redis."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import AsyncMock, Mock

import fakeredis
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from redis.exceptions import ReadOnlyError

from app.config import Settings, get_settings
from app.core.datetimes import utc_now
from app.db.models.webhook import Webhook, WebhookDelivery
from app.db.session import get_session_context
from app.security import auth, login_throttle
from tests.test_api_keys import create_key
from tests.test_security import add_user, bearer, ensure_roles, login

URL = "/api/auth/session"
ME = "/api/auth/me"
ACCENT = URL + "/accent"
APPEARANCE = URL + "/appearance"
GUEST = {"profile_key": None, "accent_color": None}
GUEST_APPEARANCE = {**GUEST, "theme": None, "locale": None}
OPERATIONS = "/api/health/operations"
COOKIE = "__Host-mdhaps-session"
HEADERS = {"X-MDHAPS-Session": "1", "Origin": "https://cms.example.org"}
LOGIN = {"email": "writer@example.com", "password": "password123"}


def test_revocation_covers_the_final_fraction_of_a_second(monkeypatch):
    store = AsyncMock()
    clock = Mock()
    clock.now.return_value = datetime.fromtimestamp(10.5, UTC)
    monkeypatch.setattr(auth, "datetime", clock)
    monkeypatch.setattr(auth, "_get_redis_client", lambda url: store)
    asyncio.run(auth.revoke_token("access", {"exp": 11}, get_settings()))
    asyncio.run(auth.consume_token("refresh", {"exp": 12}, get_settings()))
    assert store.setex.await_args.args[1] == 1
    assert store.set.await_args.kwargs["ex"] == 2


@pytest.fixture
def browser(api, monkeypatch):
    client, admin = api
    add_user(client, admin, "writer", ensure_roles(client, admin)["editor"])
    monkeypatch.setattr(get_settings(), "environment", "production")
    monkeypatch.setattr(get_settings(), "admin_origins", [])
    client.base_url = HEADERS["Origin"]
    return client


def sign_in(client):
    result = client.post(URL + "/login", headers=HEADERS, json=LOGIN)
    assert result.status_code == 200, result.text
    assert set(result.json()) == {"user"}
    assert "no-store" in result.headers["cache-control"]
    cookie = result.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("httponly", "secure", "samesite=strict", "path=/", "max-age="))
    assert "domain=" not in cookie
    handle = client.cookies[COOKIE]
    assert "." not in handle
    return handle


def test_browser_rotation_replay_logout_and_independent_machine_session(browser):
    machine = login(browser, "writer").json()
    assert "access_token" in machine and not browser.cookies
    handle = sign_in(browser)
    assert browser.get(ME, headers=HEADERS).json()["email"] == LOGIN["email"]
    assert browser.get(ME).status_code == 401  # anonymous even with a valid cookie
    assert browser.get(ME, headers={"X-MDHAPS-Session": "1"}).status_code == 200
    rotated = browser.post(URL + "/refresh", headers=HEADERS)
    assert rotated.status_code == 200 and set(rotated.json()) == {"message"}
    assert browser.cookies[COOKIE] != handle
    stale = TestClient(browser.app, base_url=HEADERS["Origin"], cookies={COOKIE: handle})
    assert stale.get(ME, headers=HEADERS).status_code == 401
    assert stale.post(URL + "/refresh", headers=HEADERS).status_code == 401
    after = browser.cookies[COOKIE]
    assert browser.post(URL + "/logout", headers=HEADERS).status_code == 200
    assert not browser.cookies
    stale.cookies.set(COOKIE, after)
    assert stale.post(URL + "/refresh", headers=HEADERS).status_code == 401
    assert browser.post("/api/auth/refresh", json={"refresh_token": machine["refresh_token"]}).status_code == 200


def test_cross_site_requests_with_a_real_session_cookie_cannot_use_it(browser):
    """A browser may transmit Strict cookies even on a foreign navigation."""
    machine = bearer(login(browser, "writer").json())
    initial = sign_in(browser)
    profile = browser.get(APPEARANCE, headers=HEADERS).json()
    appearance = {"profile_key": profile["profile_key"], "accent_color": "#112233"}
    password = {"current_password": LOGIN["password"], "new_password": "another-test-password"}
    protected = (
        ("GET", ME, None),
        ("GET", ACCENT, None),
        ("GET", APPEARANCE, None),
        ("POST", URL + "/login", LOGIN),
        ("POST", URL + "/refresh", None),
        ("POST", URL + "/logout", None),
        ("POST", URL + "/change-password", password),
        ("PATCH", APPEARANCE, appearance),
        ("PUT", ACCENT, appearance),
    )
    # Isolate each check: wrong Origin with the marker, cross-site metadata
    # with an otherwise trusted origin, and a plain request without the marker.
    for headers in (
        {**HEADERS, "Origin": "https://foreign.invalid"},
        {**HEADERS, "Sec-Fetch-Site": "cross-site"},
        {"Origin": HEADERS["Origin"]},
    ):
        for method, path, body in protected:
            response = browser.request(method, path, headers=headers, json=body)
            carried_session = COOKIE + "=" in response.request.headers.get("cookie", "")
            assert carried_session
            anonymous = path == ME and "X-MDHAPS-Session" not in headers
            assert response.status_code == (401 if anonymous else 403)
            assert "set-cookie" not in response.headers
        same_session = browser.cookies[COOKIE] == initial
        assert same_session
        assert browser.get(ME, headers=HEADERS).status_code == 200
        assert browser.get(APPEARANCE, headers=HEADERS).json() == profile

    # An ordinary API request still uses its own authentication channel.
    assert browser.get(ME, headers=machine).status_code == 200
    assert browser.get(ME, headers={**HEADERS, **machine}).status_code == 403
    assert browser.get("/api/health").status_code == 200
    assert browser.post(URL + "/logout", headers=HEADERS).status_code == 200
    assert browser.get(ME, headers=machine).status_code == 200


def test_password_rotation_invalidates_other_sessions(browser):
    old = TestClient(browser.app, base_url=HEADERS["Origin"])
    sign_in(old)
    key = old.get(ACCENT, headers=HEADERS).json()["profile_key"]
    handle = sign_in(browser)
    data = {"current_password": LOGIN["password"], "new_password": "changed-password"}
    assert browser.post("/api/auth/change-password", headers=HEADERS, json=data).status_code == 403
    result = browser.post(URL + "/change-password", headers=HEADERS, json=data)
    assert result.status_code == 200 and set(result.json()) == {"message"}
    assert browser.cookies[COOKIE] != handle
    assert browser.get(ME, headers=HEADERS).status_code == 200
    assert old.get(ME, headers=HEADERS).status_code == 401
    assert old.get(ACCENT, headers=HEADERS).json() == GUEST
    assert old.put(
        ACCENT, headers=HEADERS, json={"profile_key": key, "accent_color": "#123456"}
    ).status_code == 401
    assert old.post(URL + "/refresh", headers=HEADERS).status_code == 401


def test_refresh_and_logout_with_expired_access(browser, monkeypatch):
    create = auth.create_access_token
    monkeypatch.setattr(
        auth, "create_access_token",
        lambda payload, settings: create(payload, settings, expires_delta=timedelta(seconds=-1)),
    )
    original = sign_in(browser)
    assert browser.get(ME, headers=HEADERS).status_code == 401
    key = browser.get(ACCENT, headers=HEADERS).json()["profile_key"]
    color = {"profile_key": key, "accent_color": "#abcdef"}
    assert browser.put(ACCENT, headers=HEADERS, json=color).json() == color
    assert browser.cookies[COOKIE] == original
    assert browser.get(ME, headers=HEADERS).status_code == 401
    assert browser.post(URL + "/refresh", headers=HEADERS).status_code == 200
    assert browser.get(ACCENT, headers=HEADERS).json() == color
    assert browser.get(ME, headers=HEADERS).status_code == 401
    assert browser.post(URL + "/logout", headers=HEADERS).status_code == 200
    assert not browser.cookies


def test_accent_site_origin_gets_only_a_private_preference(browser, monkeypatch):
    site = {**HEADERS, "Origin": "https://www.example.org"}
    assert browser.get(ACCENT, headers=site).status_code == 403
    monkeypatch.setattr(get_settings(), "appearance_origins", [site["Origin"]])
    assert browser.get(ACCENT, headers=site).json() == GUEST
    sign_in(browser)
    initial = browser.get(ACCENT, headers=site)
    assert initial.status_code == 200 and "no-store" in initial.headers["cache-control"]
    key = initial.json()["profile_key"]
    assert initial.json() == {"profile_key": key, "accent_color": None}
    assert key and key != browser.cookies[COOKIE]
    assert key != browser.get(ME, headers=HEADERS).json()["id"]
    assert browser.get(ME, headers=site).status_code == 403
    assert browser.post(URL + "/refresh", headers=site).status_code == 403
    change = {"profile_key": key, "accent_color": "#0aBcD9"}
    for headers in (
        {"Origin": site["Origin"]},
        {"X-MDHAPS-Session": "1"},
        {**site, "Origin": "https://unknown.example.org"},
        {**site, "Sec-Fetch-Site": "cross-site"},
        {**site, "Authorization": "Bearer ignored"},
        {**site, "X-API-Key": "ignored"},
    ):
        assert browser.put(ACCENT, headers=headers, json=change).status_code == 403
    assert browser.get(ACCENT, headers=HEADERS).json() == initial.json()
    saved = browser.put(ACCENT, headers=site, json=change)
    assert saved.status_code == 200 and "no-store" in saved.headers["cache-control"]
    assert saved.json() == {"profile_key": key, "accent_color": "#0abcd9"}
    assert browser.get(ME, headers=HEADERS).json()["accent_color"] == "#0abcd9"
    other = TestClient(browser.app, base_url=HEADERS["Origin"])
    sign_in(other)
    assert other.get(ACCENT, headers=HEADERS).json() == saved.json()
    reset = other.put(ACCENT, headers=HEADERS, json=initial.json())
    assert reset.json() == initial.json() == browser.get(ACCENT, headers=site).json()
    assert browser.post(URL + "/logout", headers=HEADERS).status_code == 200
    assert browser.get(ACCENT, headers=site).json() == GUEST
    assert browser.put(ACCENT, headers=site, json=change).status_code == 401


def test_accent_rejects_malformed_updates_and_account_switches(browser, api):
    _, admin = api
    writer = sign_in(browser)
    old = browser.get(ACCENT, headers=HEADERS).json()
    change = {**old, "accent_color": "#ffee00"}
    for value in ("abc", "#abc", "001122", "#fff00000", "#112233\n", "#xyzzzz", 5, False):
        invalid = {**change, "accent_color": value}
        assert browser.put(ACCENT, headers=HEADERS, json=invalid).status_code == 422
    for invalid in ({"accent_color": None}, {"profile_key": old["profile_key"]}, {**change, "id": "x"}):
        assert browser.put(ACCENT, headers=HEADERS, json=invalid).status_code == 422
    second_id = add_user(browser, admin, "second", ensure_roles(browser, admin)["editor"])
    second = browser.post(URL + "/login", headers=HEADERS, json={**LOGIN, "email": "second@example.com"})
    assert second.status_code == 200 and browser.cookies[COOKIE] != writer
    assert browser.put(ACCENT, headers=HEADERS, json=change).status_code == 409
    current = browser.get(ACCENT, headers=HEADERS).json()
    assert current["profile_key"] != old["profile_key"] and current["accent_color"] is None
    assert browser.patch(
        f"/api/admin/users/{second_id}", headers=admin, json={"is_active": False}
    ).status_code == 200
    assert browser.get(ACCENT, headers=HEADERS).json() == GUEST
    assert browser.put(ACCENT, headers=HEADERS, json=current).status_code == 401
    assert browser.patch(
        APPEARANCE, headers=HEADERS, json={**current, "expected": {"accent_color": "#123456"}}
    ).status_code == 401
    sign_in(browser)
    assert browser.get(ACCENT, headers=HEADERS).json() == old


def test_appearance_shares_explicit_changes_without_overwriting_other_fields(browser, monkeypatch):
    site = {**HEADERS, "Origin": "https://www.example.org"}
    assert browser.get(APPEARANCE, headers=site).status_code == 403
    monkeypatch.setattr(get_settings(), "appearance_origins", [site["Origin"]])
    assert browser.get(APPEARANCE, headers=site).json() == GUEST_APPEARANCE
    assert browser.patch(
        APPEARANCE, headers=site, json={"profile_key": "0" * 64, "theme": "dark"}
    ).status_code == 401

    sign_in(browser)
    initial = browser.get(APPEARANCE, headers=HEADERS)
    assert initial.status_code == 200 and "no-store" in initial.headers["cache-control"]
    key = initial.json()["profile_key"]
    expected = {**GUEST_APPEARANCE, "profile_key": key}
    assert initial.json() == expected
    other = TestClient(browser.app, base_url=HEADERS["Origin"])
    sign_in(other)
    assert other.get(APPEARANCE, headers=site).json() == expected
    assert other.get(ME, headers=site).status_code == 403

    def save(client, headers, **changes):
        result = client.patch(APPEARANCE, headers=headers, json={"profile_key": key, **changes})
        assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
        expected.update(changes)
        assert result.json() == expected

    save(browser, HEADERS, theme="dark")
    save(other, site, locale="ru")
    legacy = {"profile_key": key, "accent_color": "#ff612f"}
    assert browser.put(ACCENT, headers=HEADERS, json=legacy).json() == legacy
    expected.update(legacy)
    assert other.get(APPEARANCE, headers=site).json() == expected
    assert other.get(ACCENT, headers=site).json() == legacy
    save(other, site, theme="light", locale="ar", accent_color="#aabbcc")
    me = browser.get(ME, headers=HEADERS).json()
    assert "profile_key" not in me
    assert {k: me[k] for k in ("theme", "locale", "accent_color")} == {
        "theme": "light", "locale": "ar", "accent_color": "#aabbcc",
    }
    save(browser, HEADERS, locale=None)
    save(other, site, theme=None, accent_color=None)
    assert browser.get(APPEARANCE, headers=HEADERS).json() == initial.json()


def test_appearance_preconditions_cover_only_changed_fields_and_allow_resets(browser):
    sign_in(browser)
    initial = browser.get(APPEARANCE, headers=HEADERS).json()
    key = initial["profile_key"]

    def patch(expected, **changes):
        data = {"profile_key": key, "expected": expected, **changes}
        return browser.patch(APPEARANCE, headers=HEADERS, json=data)

    assert patch({"theme": None}, theme="dark").status_code == 200
    # A client that read the original snapshot can still change independent fields.
    result = patch({"locale": None, "accent_color": None}, locale="ar", accent_color="#AbCdEf")
    saved = {**initial, "theme": "dark", "locale": "ar", "accent_color": "#abcdef"}
    assert result.status_code == 200 and result.json() == saved

    # One stale comparison must also prevent the matching field from being updated.
    for expected in ({"locale": None, "theme": "dark"}, {"locale": "ar", "theme": "light"}):
        conflict = patch(expected, locale="ru", theme=None)
        assert conflict.status_code == 412
        assert conflict.json() == {"detail": "Display preferences have changed"}
        assert browser.get(APPEARANCE, headers=HEADERS).json() == saved

    reset = patch(
        {"locale": "ar", "theme": "dark", "accent_color": "#ABCDEF"},
        locale=None, theme=None, accent_color=None,
    )
    assert reset.status_code == 200 and reset.json() == initial
    assert patch({"accent_color": "#abcdef"}, accent_color="#123456").status_code == 412
    assert browser.get(APPEARANCE, headers=HEADERS).json() == initial


def test_concurrent_appearance_writers_with_one_snapshot_have_one_winner(browser):
    other = TestClient(browser.app, base_url=HEADERS["Origin"])
    sign_in(browser)
    sign_in(other)
    initial = browser.get(APPEARANCE, headers=HEADERS).json()
    assert other.get(APPEARANCE, headers=HEADERS).json() == initial
    barrier = Barrier(2, timeout=15)

    def save(client, locale):
        data = {
            "profile_key": initial["profile_key"],
            "locale": locale,
            "expected": {"locale": initial["locale"]},
        }
        barrier.wait()
        return client.patch(APPEARANCE, headers=HEADERS, json=data)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = pool.map(save, [browser, other], ["ar", "ru"])
        winner, conflict = sorted(responses, key=lambda response: response.status_code)
    assert (winner.status_code, conflict.status_code) == (200, 412)
    assert winner.json()["locale"] in {"ar", "ru"}
    assert browser.get(APPEARANCE, headers=HEADERS).json() == winner.json()


def test_appearance_rejects_invalid_preconditions(browser):
    sign_in(browser)
    initial = browser.get(APPEARANCE, headers=HEADERS).json()
    key = initial["profile_key"]
    for expected in (
        None, [], False, "ar", {}, {"theme": None}, {"locale": None, "theme": None},
        {"locale": None, "profile_key": key}, {"locale": None, "extra": None},
        {"locale": 1}, {"locale": "xx"}, {"locale": "EN"},
    ):
        data = {"profile_key": key, "locale": "ar", "expected": expected}
        assert browser.patch(APPEARANCE, headers=HEADERS, json=data).status_code == 422, expected
    for invalid in (
        {"expected": {"locale": None}},
        {"theme": None, "expected": {"theme": "system"}},
        {"accent_color": None, "expected": {"accent_color": "#abc"}},
        {"locale": "ar", "theme": None, "expected": {"locale": None}},
        {"locale": "ar", "unknown": None, "expected": {"locale": None}},
    ):
        data = {"profile_key": key, **invalid}
        assert browser.patch(APPEARANCE, headers=HEADERS, json=data).status_code == 422, invalid
    assert browser.get(APPEARANCE, headers=HEADERS).json() == initial


def test_appearance_rejects_invalid_or_stale_writes(browser, api):
    _, admin = api
    sign_in(browser)
    key = browser.get(APPEARANCE, headers=HEADERS).json()["profile_key"]
    update = {"profile_key": key, "locale": "ja", "theme": "dark"}
    for invalid in (
        {}, {"locale": "en-US"}, {"locale": "EN"}, {"locale": "ru "}, {"locale": "xx"},
        {"locale": 1}, {"theme": "system"}, {"theme": False}, {"theme": "DARK"},
        {"accent_color": "red"}, {"theme": "dark", "email": "new@example.org"},
    ):
        response = browser.patch(APPEARANCE, headers=HEADERS, json={"profile_key": key, **invalid})
        assert response.status_code == 422, invalid
    assert browser.patch(APPEARANCE, headers=HEADERS, json={"locale": "en"}).status_code == 422
    for headers in (
        {"Origin": HEADERS["Origin"]}, {"X-MDHAPS-Session": "1"},
        {**HEADERS, "Origin": "https://untrusted.example.org"},
        {**HEADERS, "Authorization": "Bearer ignored"}, {**HEADERS, "X-API-Key": "ignored"},
    ):
        assert browser.patch(APPEARANCE, headers=headers, json=update).status_code == 403
    assert browser.get(APPEARANCE, headers=HEADERS).json() == {**GUEST_APPEARANCE, "profile_key": key}
    assert browser.patch(APPEARANCE, headers=HEADERS, json=update).status_code == 200

    add_user(browser, admin, "second", ensure_roles(browser, admin)["editor"])
    second = browser.post(URL + "/login", headers=HEADERS, json={**LOGIN, "email": "second@example.com"})
    assert second.status_code == 200
    assert browser.patch(APPEARANCE, headers=HEADERS, json=update).status_code == 409
    stale = {**update, "expected": {"locale": "ja", "theme": "dark"}}
    assert browser.patch(APPEARANCE, headers=HEADERS, json=stale).status_code == 409
    second_key = browser.get(APPEARANCE, headers=HEADERS).json()["profile_key"]
    assert second_key and second_key != key
    assert browser.get(APPEARANCE, headers=HEADERS).json() == {**GUEST_APPEARANCE, "profile_key": second_key}
    assert browser.patch(
        APPEARANCE, headers=HEADERS, json={"profile_key": second_key, "theme": "light", "locale": "fr"}
    ).status_code == 200
    sign_in(browser)
    assert browser.get(APPEARANCE, headers=HEADERS).json() == {**update, "accent_color": None}


def test_accent_cannot_outlive_either_revocation_or_session_expiry(browser, monkeypatch):
    settings = get_settings()
    for field in ("access_token", "refresh_token"):
        handle = sign_in(browser)
        current = browser.get(ACCENT, headers=HEADERS).json()

        async def revoke(name, cookie):
            client = auth._get_redis_client(settings.redis_url)
            raw = await client.get(f"admin_session:{auth._token_hash(cookie)}")
            pair = auth.TokenPair.model_validate_json(raw)
            token = getattr(pair, name)
            await auth.revoke_token(token, auth.decode_token(token, settings), settings)

        asyncio.run(revoke(field, handle))
        assert browser.get(ACCENT, headers=HEADERS).json() == GUEST
        assert browser.put(ACCENT, headers=HEADERS, json=current).status_code == 401
    create = auth.create_refresh_token
    monkeypatch.setattr(
        auth, "create_refresh_token",
        lambda payload, settings: create(payload, settings, expires_delta=timedelta(seconds=-1)),
    )
    sign_in(browser)
    assert browser.get(ACCENT, headers=HEADERS).json() == GUEST
    assert browser.put(ACCENT, headers=HEADERS, json=current).status_code == 401


def test_session_outage_fails_closed_and_recovers_without_disabling_public_reads(browser, api, monkeypatch):
    _, admin = api
    sign_in(browser)
    operations = {"X-API-Key": create_key(browser, admin, ["operations:read"])["key"]}
    writer = {"X-API-Key": create_key(browser, admin, ["content:write"])["key"]}
    ready = "/api/health/editorial"
    assert browser.get(ready).json()["checks"] == {"database": True, "sessions": True}
    server = fakeredis.FakeServer()
    server.connected = False

    def dead_redis(*args, **kwargs):
        return fakeredis.FakeAsyncRedis(server=server, decode_responses=True)

    with monkeypatch.context() as outage:
        outage.setattr(auth, "_get_redis_client", dead_redis)
        outage.setattr(login_throttle, "get_redis", dead_redis)
        assert browser.get("/api/health/ready").status_code == 200
        editorial = browser.get(ready)
        assert editorial.status_code == 503
        assert editorial.json()["checks"] == {"database": True, "sessions": False}
        assert browser.get("/api/content/post").status_code == 200
        assert browser.get(ME, headers=HEADERS).status_code == 503
        assert browser.get(ACCENT, headers=HEADERS).status_code == 503
        assert browser.get(ME, headers=admin).status_code == 503
        assert login(browser, "writer").status_code == 503
        assert browser.post(URL + "/login", headers=HEADERS, json=LOGIN).status_code == 503
        assert browser.post(URL + "/refresh", headers=HEADERS).status_code == 503
        assert browser.post(OPERATIONS + "/reindex", headers=admin).status_code == 503
        assert browser.get(OPERATIONS, headers=operations).status_code == 200
        assert browser.post("/api/content/post", headers=writer, json={"slug": "paused"}).status_code == 503
    assert browser.get(ready).status_code == 200
    assert browser.get(ME, headers=HEADERS).status_code == 200


def test_read_only_replica_does_not_report_editorial_readiness(browser, monkeypatch):
    sign_in(browser)
    real_client = auth._get_redis_client

    def read_only(url):
        client = real_client(url)

        def unavailable(*args, **kwargs):
            raise ReadOnlyError("read-only replica")

        client.pipeline = unavailable
        return client

    monkeypatch.setattr(auth, "_get_redis_client", read_only)
    assert browser.get("/api/health/editorial").status_code == 503
    assert browser.get(ME, headers=HEADERS).status_code == 200
    current = browser.get(ACCENT, headers=HEADERS).json()
    assert browser.put(ACCENT, headers=HEADERS, json=current).status_code == 503
    assert browser.post(OPERATIONS + "/retry", headers=HEADERS).status_code == 503
    assert login(browser, "writer").status_code == 503


def test_production_admin_origins_are_exact_https_origins():
    common = {"environment": "production", "secret_key": "s" * 48, "jwt_secret_key": "k" * 48}
    for invalid in ("*", "https://*.example.org", "http://cms.example.org", "https://cms.example.org/admin"):
        with pytest.raises(ValidationError):
            Settings(**common, admin_origins=invalid)
        with pytest.raises(ValidationError):
            Settings(**common, appearance_origins=invalid)
    settings = Settings(**common, admin_origins="https://cms.example.org,https://cms.example.net")
    assert settings.admin_origins == ["https://cms.example.org", "https://cms.example.net"]


def test_monitor_scope_is_read_only_and_does_not_expand_existing_keys(api):
    client, admin = api
    key = create_key(client, admin, ["operations:read"])
    monitor = {"X-API-Key": key["key"]}
    wildcard = {"X-API-Key": create_key(client, admin, ["*"])["key"]}

    async def deliveries():
        async with get_session_context() as session:
            hook = Webhook(
                secret="monitor", url="https://example.org", events=["content.created"],
                created_by=auth.decode_token(admin["Authorization"][7:], get_settings())["sub"],
            )
            session.add(hook)
            await session.flush()
            for i in (1, 90):
                session.add(WebhookDelivery(
                    webhook_id=hook.id, event_type="content.created", event_id=f"event-{i}",
                    payload={}, status="failed", completed_at=utc_now() - timedelta(minutes=i),
                ))
            await session.commit()

    asyncio.run(deliveries())
    status = client.get(OPERATIONS, headers=monitor)
    assert status.status_code == 200, status.text
    assert status.json()["webhook_failures_1h"] == 1
    assert status.json()["webhooks"]["failed"] == 2
    assert client.get(OPERATIONS, headers=wildcard).status_code == 403
    assert client.get(OPERATIONS + "/pool", headers=wildcard).status_code == 403
    pool = client.get(OPERATIONS + "/pool", headers=monitor)
    assert pool.status_code == 200 and set(pool.json()) == {"database_pool"}
    # This TestClient fixture deliberately uses NullPool on both databases.
    assert pool.json()["database_pool"] is None
    assert client.post(OPERATIONS + "/reindex", headers=monitor).status_code == 403
    assert client.post(OPERATIONS + "/retry", headers=monitor).status_code == 403
    assert client.get("/api/api-keys", headers=monitor).status_code == 403


def test_existing_settings_manager_keeps_operations_access_and_can_delegate_read_only(api):
    client, admin = api
    roles = "/api/admin/roles"
    role = client.post(
        roles, headers=admin,
        json={"name": "operator", "permissions": ["settings:manage", "api_keys:manage"]},
    ).json()
    add_user(client, admin, "operator", role["id"])
    operator = bearer(login(client, "operator").json())
    assert client.get(OPERATIONS, headers=operator).status_code == 200
    assert client.post(OPERATIONS + "/retry", headers=operator).status_code == 200
    key = create_key(client, operator, ["operations:read"])
    assert client.get(OPERATIONS, headers={"X-API-Key": key["key"]}).status_code == 200
    update = client.patch(
        f"{roles}/{role['id']}", headers=admin, json={"permissions": ["operations:read"]},
    )
    assert update.status_code == 200, update.text
    assert client.get(OPERATIONS, headers=operator).status_code == 200
    assert client.post(OPERATIONS + "/retry", headers=operator).status_code == 403
    assert client.get(OPERATIONS, headers={"X-API-Key": key["key"]}).status_code == 401
