"""Anonymous form attempts, opt-outs and upgrades of existing ClickHouse databases."""

import hashlib
import json

import pytest

from app.config import get_settings
from app.core import analytics
from app.services import form_submissions
from tests.test_analytics import CHROME, GOOGLEBOT, clickhouse, needs_clickhouse  # noqa: F401
from tests.test_forms import FORMS, PUBLIC, create, definition

HEADERS = {"user-agent": CHROME, "x-mdhaps-source": "/services/house"}
VIEW = {"version": 1, "locale": "ar"}


@pytest.fixture
def tracked(api, monkeypatch):
    settings = get_settings().model_copy(update={"clickhouse_host": "buffer-only"})
    monkeypatch.setattr(analytics, "_settings", settings)
    monkeypatch.setattr(analytics, "_page_views", [])
    monkeypatch.setattr(analytics, "_form_events", [])
    create(api)
    return api[0]


def start(client, headers=HEADERS):
    response = client.post(PUBLIC + "/view", json=VIEW, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["token"]


def focus(client, token, headers=HEADERS, **extra):
    response = client.post(
        PUBLIC + "/field", headers=headers, json={"token": token, "field": "email"} | extra
    )
    assert response.status_code == 204
    assert not response.content


def submit(client, token, headers=HEADERS, consent=True):
    data = {
        **VIEW,
        "token": token,
        "website": "",
        "consent": consent,
        "values": {"email": "private@example.com"},
    }
    return client.post(
        PUBLIC + "/submit", files={"payload": (None, json.dumps(data))}, headers=headers
    )


def test_only_the_live_challenge_and_real_fields_count(tracked):
    token = start(tracked)
    rows = analytics._form_events
    focus(tracked, token, field="not_present")
    focus(tracked, token, value="private")
    focus(tracked, token, event="submit")
    focus(tracked, token, field="x" * 600)
    focus(tracked, "a." + "b" * 43)
    assert submit(tracked, token, consent=False).status_code == 422
    assert len(rows) == 1

    focus(tracked, token)
    assert submit(tracked, token).status_code == 201
    assert submit(tracked, token).status_code == 409
    focus(tracked, token)
    assert analytics.buffer_status()["queued"] == 3
    assert [row[5:] for row in rows] == [
        ["open", "", "/services/house"],
        ["field", "email", ""],
        ["submit", "", ""],
    ]
    assert all(row[2:5] == ["consultation", 1, "ar"] for row in rows)
    assert len({row[1] for row in rows}) == 1
    for value in (token, hashlib.sha256(token.encode()).hexdigest(), CHROME, "private@example.com"):
        assert value not in repr(rows)
    start(tracked, HEADERS | {"x-mdhaps-source": "direct"})
    assert rows[-1][1] != rows[0][1] and rows[-1][-1] == ""


def test_focus_budget_and_old_versions(tracked, api):
    token = start(tracked)
    form_submissions._focus_limits[hashlib.sha256(token.encode()).hexdigest()] = 64
    focus(tracked, token)
    assert len(analytics._form_events) == 1
    token = start(tracked)
    _, admin = api
    form = tracked.get(FORMS, headers=admin).json()["forms"][0]
    res = tracked.put(FORMS + "/" + form["id"], headers=admin, json=definition(version=1))
    assert res.status_code == 200
    focus(tracked, token)
    assert len(analytics._form_events) == 2


def test_privacy_and_legacy_clients_can_still_submit(tracked):
    for headers in (
        {"user-agent": CHROME},
        HEADERS | {"dnt": "1"},
        HEADERS | {"sec-gpc": "1"},
        HEADERS | {"user-agent": GOOGLEBOT},
    ):
        token = start(tracked, headers)
        assert not token.startswith("a.")
        focus(tracked, token)
        assert submit(tracked, token).status_code == 201
        assert not analytics._form_events

    token = start(tracked)
    focus(tracked, token, HEADERS | {"dnt": "1"})
    assert submit(tracked, token, HEADERS | {"sec-gpc": "1"}).status_code == 201
    assert len(analytics._form_events) == 1


def test_buffer_failure_never_turns_a_committed_lead_into_a_retry(tracked, monkeypatch):
    def fail(*args):
        raise RuntimeError("queue unavailable")

    monkeypatch.setattr(analytics, "_push", fail)
    token = start(tracked)
    focus(tracked, token)
    assert submit(tracked, token).status_code == 201
    assert submit(tracked, token).status_code == 409
    assert not analytics._form_events


def test_source_path_does_not_accept_personal_data_or_external_destinations():
    for source in (
        "/blog?name=private",
        "/home#form",
        "/x@host",
        "/preview/page",
        "/admin/profile",
        "//outside",
        "/%2F",
        "/../admin",
        "/ru/forms/consultation",
        "https://outside",
        "/a\\b",
    ):
        assert analytics.form_source(source) == ""
    assert analytics.form_source("/") == "/"
    assert analytics.form_source("/ru/blog/article-10") == "/ru/blog/article-10"


def test_page_view_language_and_privacy(tracked):
    url = "/api/analytics/collect"
    data = {"path": "/services/house", "locale": "hi"}
    for flag in ("dnt", "sec-gpc"):
        tracked.post(url, headers=HEADERS | {flag: "1"}, json=data)
    tracked.post(url, headers=HEADERS, json=data | {"path": "/?preview_token=test"})
    assert not analytics._page_views
    tracked.post(url, headers=HEADERS, json=data)
    tracked.post(url, headers=HEADERS, json=data | {"locale": "invalid"})
    assert [row[-1] for row in analytics._page_views] == ["hi", ""]


@needs_clickhouse
def test_upgrade_and_real_form_events(clickhouse, monkeypatch):  # noqa: F811
    client, admin = clickhouse
    monkeypatch.setattr(analytics, "_form_events", [])
    db = analytics._db()
    conn = analytics._connect_sync()
    try:
        conn.command(f"ALTER TABLE {db}.page_views DROP COLUMN locale")
        conn.command(f"INSERT INTO {db}.page_views(timestamp,path) VALUES (now(),'/old')")
        create(clickhouse)
        client.post("/api/analytics/collect", headers=HEADERS, json={"path": "/", "locale": "ru"})
        token = start(client)
        focus(client, token)
        assert submit(client, token).status_code == 201
        assert client.get("/api/analytics/summary", headers=admin).status_code == 200
        assert conn.query(f"SELECT path,locale FROM {db}.page_views ORDER BY path").result_rows == [
            ("/", "ru"),
            ("/old", ""),
        ]
        assert conn.query(
            f"SELECT count(),uniqExact(attempt),uniqExact(event),max(source),max(field) "
            f"FROM {db}.form_events"
        ).result_rows == [(3, 1, 3, "/services/house", "email")]
    finally:
        conn.close()
