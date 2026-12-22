"""Browser writes require an explicit admin origin and a non-simple header."""

from app.config import get_settings
from seed_consts import ROOT_EMAIL, ROOT_PASSWORD

URL = "/api/auth/session"
ORIGIN = "http://localhost:3011"
VALID = {"Origin": ORIGIN, "X-MDHAPS-Session": "1"}
PASSWORDS = {"current_password": ROOT_PASSWORD, "new_password": "new-password"}
SIGN_IN = {"email": ROOT_EMAIL, "password": ROOT_PASSWORD}


def test_untrusted_origin_or_simple_request_cannot_start_change_or_end_a_session(client):
    invalid = (
        {},
        {"Origin": ORIGIN},
        {"X-MDHAPS-Session": "1"},
        {**VALID, "Origin": "null"},
        {**VALID, "Origin": "http://localhost:3010"},  # public site is not the console
        {**VALID, "Origin": "https://other.example.org"},
        {**VALID, "Sec-Fetch-Site": "cross-site"},
        {**VALID, "Authorization": "Bearer ignored"},
        {**VALID, "X-API-Key": "ignored"},
        {**VALID, "X-MDHAPS-Session": "0"},
    )
    for headers in invalid:
        assert client.post(URL + "/login", headers=headers, json=SIGN_IN).status_code == 403
    assert not client.cookies
    assert client.post(URL + "/login", headers=VALID, json=SIGN_IN).status_code == 200
    for headers in invalid:
        assert client.post(URL + "/refresh", headers=headers).status_code == 403
        assert client.post(URL + "/logout", headers=headers).status_code == 403
        assert client.post(URL + "/change-password", headers=headers, json=PASSWORDS).status_code == 403
    assert client.get("/api/auth/me", headers=VALID).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/change-password", headers=VALID, json=PASSWORDS).status_code == 403
    assert client.post("/api/auth/change-password", json=PASSWORDS).status_code == 401


def test_cookie_alone_cannot_publish_or_read_a_draft(client):
    assert client.post(URL + "/login", headers=VALID, json=SIGN_IN).status_code == 200
    data = {"slug": "cookie-isolation", "fields": {"title": "Draft", "body": "text"}}
    endpoint = "/api/content/post"
    assert client.post(endpoint, json=data).status_code == 401
    other = {**VALID, "Origin": "http://localhost:3010"}
    assert client.post(endpoint, headers=other, json=data).status_code == 403
    assert client.post(endpoint, headers=VALID, json=data).status_code == 201
    url = endpoint + "/cookie-isolation"
    assert client.get(url, headers=VALID).status_code == 200
    assert client.get(url).status_code == 404
    assert client.get(url, headers=other).status_code == 403
    assert client.delete(url).status_code == 401
    assert client.delete(url, headers=other).status_code == 403


def test_admin_origin_allowlist_is_independent_of_public_cors_origins(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_origins", ["https://editor.example.org"])
    assert client.post(URL + "/login", headers=VALID, json=SIGN_IN).status_code == 403
    with_editor = {**VALID, "Origin": "https://editor.example.org"}
    assert client.post(URL + "/login", headers=with_editor, json=SIGN_IN).status_code == 200
    assert client.get("/api/auth/me", headers={"X-MDHAPS-Session": "1"}).status_code == 403
    assert client.get("/api/auth/me", headers=VALID).status_code == 403
    assert client.get("/api/auth/me", headers=with_editor).status_code == 200
