"""Visitor analytics: collecting page views and searches, reports.

The ClickHouse tests run when CLICKHOUSE_TEST_HOST is set (CI starts a
ClickHouse; locally e.g. CLICKHOUSE_TEST_HOST=127.0.0.1 CLICKHOUSE_TEST_PORT=8123).
Each test uses its own database and drops it afterwards.
"""

import asyncio
import os
import threading
import time
import uuid
from datetime import date
from types import SimpleNamespace

import clickhouse_connect
import pytest

import app.core.analytics as analytics
from app.config import get_settings
from tests.test_security import add_user, bearer, ensure_roles, login

CH_HOST = os.environ.get("CLICKHOUSE_TEST_HOST")
CH_PORT = int(os.environ.get("CLICKHOUSE_TEST_PORT", "8123"))
CH_USER = os.environ.get("CLICKHOUSE_TEST_USER", "default")
CH_PASSWORD = os.environ.get("CLICKHOUSE_TEST_PASSWORD", "")
needs_clickhouse = pytest.mark.skipif(not CH_HOST, reason="CLICKHOUSE_TEST_HOST is not set")

CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36")
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
          "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1")
IPAD = ("Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1")
GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"


def test_user_agents_are_classified():
    assert analytics.parse_user_agent(CHROME) == ("desktop", "Chrome", "Windows")
    assert analytics.parse_user_agent(IPHONE) == ("mobile", "Safari", "iOS")
    assert analytics.parse_user_agent(IPAD) == ("tablet", "Safari", "iOS")
    edge = CHROME + " Edg/129.0.0.0"
    assert analytics.parse_user_agent(edge)[1] == "Edge"
    assert analytics.is_bot(GOOGLEBOT)
    assert analytics.is_bot("")
    assert analytics.is_bot("curl/8.5.0")
    assert not analytics.is_bot(CHROME)


def test_visitor_is_the_same_within_a_day_only():
    day = date(2026, 9, 26)
    first = analytics.visitor_id("203.0.113.5", CHROME, "secret", day)
    assert first == analytics.visitor_id("203.0.113.5", CHROME, "secret", day)
    assert first != analytics.visitor_id("203.0.113.5", CHROME, "secret", date(2026, 9, 27))
    assert first != analytics.visitor_id("203.0.113.6", CHROME, "secret", day)
    assert first != analytics.visitor_id("203.0.113.5", CHROME, "other secret", day)
    assert 0 <= first < 2**64


def test_referrer_is_the_external_domain():
    assert analytics.referrer_domain("https://www.google.com/search?q=x", "example.com") == "google.com"
    assert analytics.referrer_domain("https://example.com/blog", "example.com") == ""
    assert analytics.referrer_domain("https://www.example.com/", "example.com:443") == ""
    assert analytics.referrer_domain("", "example.com") == ""
    assert analytics.referrer_domain("not a url", "example.com") == ""


def test_without_clickhouse_collecting_is_a_no_op(api):
    client, headers = api
    response = client.post("/api/analytics/collect", content='{"path": "/blog"}', headers={"User-Agent": CHROME})
    assert response.status_code == 204
    assert analytics._page_views == []
    assert client.get("/api/analytics/summary", headers=headers).json() == {"enabled": False}


def test_reports_need_an_editor(api):
    client, headers = api
    assert client.get("/api/analytics/summary").status_code in (401, 403)
    roles = ensure_roles(client, headers)
    add_user(client, headers, "author", roles["contributor"])
    contributor = bearer(login(client, "author").json())
    assert client.get("/api/analytics/summary", headers=contributor).status_code == 403


class GuardedClient:
    """Fake ClickHouse client that notices being used from several threads at once.

    clickhouse_connect autogenerates one session id per client and raises 'Attempt
    to execute concurrent queries within the same session' for overlapping use; this
    fake records the same overlap (max_in_use) without needing a real server. The
    short sleep widens the overlap window so the unfixed implementation cannot slip
    through by luck.
    """

    def __init__(self, delay: float = 0.03):
        self.delay = delay
        self._guard = threading.Lock()
        self._in_use = 0
        self.max_in_use = 0
        self.inserts = 0
        self.queries = 0

    def _enter(self) -> None:
        with self._guard:
            self._in_use += 1
            self.max_in_use = max(self.max_in_use, self._in_use)

    def _exit(self) -> None:
        with self._guard:
            self._in_use -= 1

    def insert(self, table, rows, column_names=None):
        self._enter()
        try:
            time.sleep(self.delay)
            self.inserts += 1
        finally:
            self._exit()

    def query(self, sql, parameters=None):
        self._enter()
        try:
            time.sleep(self.delay)
            self.queries += 1
        finally:
            self._exit()
        if "GROUP BY" in sql:  # tops, pages, searches: empty is fine, they are only iterated
            return SimpleNamespace(column_names=["name", "pageviews", "visitors"], result_rows=[])
        # totals/realtime are aggregates without GROUP BY: always exactly one row
        return SimpleNamespace(column_names=["pageviews", "visitors"], result_rows=[(0, 0)])

    def close(self):
        pass


def test_parallel_reports_and_flushes_never_use_the_client_concurrently(monkeypatch):
    """Regression: parallel summary/realtime must not overlap on the shared client.

    Both report endpoints (and the inserts of flush) used the single client from
    worker threads at the same time, and ClickHouse answered 503s at random.
    """
    settings = get_settings().model_copy(update={"clickhouse_host": "guarded"})
    monkeypatch.setattr(analytics, "_settings", settings)
    fake = GuardedClient()
    monkeypatch.setattr(analytics, "_client", fake)
    monkeypatch.setattr(analytics, "_next_attempt", 0.0)
    monkeypatch.setattr(analytics, "_page_views", [])
    monkeypatch.setattr(analytics, "_searches", [])
    # A contested asyncio lock belongs to the loop in which it first waited.
    monkeypatch.setattr(analytics, "_client_lock", asyncio.Lock())

    def queue_view():
        analytics.record_page_view(path="/", title="", referrer=None, site_host="testserver",
                                   ip="203.0.113.1", user_agent=CHROME)

    async def writer():
        for _ in range(10):
            queue_view()
            await analytics.flush()

    async def run():
        queue_view()
        results = await asyncio.gather(
            analytics.summary(7), analytics.realtime(30),
            analytics.summary(7), analytics.realtime(30),
            writer(),
        )
        for report in results[:4]:
            assert report["enabled"] is True

    asyncio.run(run())

    assert fake.queries > 0  # the reports really reached the client
    assert fake.inserts > 0  # and the buffered events were really written
    assert fake.max_in_use == 1, "the shared client was used concurrently"


@pytest.fixture
def clickhouse(api, monkeypatch):
    """Analytics on, writing to a fresh database; the background writer is not started."""
    database = f"mdhaps_test_{uuid.uuid4().hex[:12]}"
    settings = get_settings().model_copy(update={
        "clickhouse_host": CH_HOST, "clickhouse_port": CH_PORT, "clickhouse_user": CH_USER,
        "clickhouse_password": CH_PASSWORD, "clickhouse_database": database,
    })
    monkeypatch.setattr(analytics, "_settings", settings)
    monkeypatch.setattr(analytics, "_client", None)
    monkeypatch.setattr(analytics, "_next_attempt", 0.0)
    monkeypatch.setattr(analytics, "_page_views", [])
    monkeypatch.setattr(analytics, "_searches", [])
    monkeypatch.setattr(analytics, "_form_events", [])
    monkeypatch.setattr(analytics, "_client_lock", asyncio.Lock())
    monkeypatch.setattr(analytics, "_in_flight", 0)
    monkeypatch.setattr(analytics, "_dropped_events", 0)
    yield api
    try:
        if analytics._client is not None:
            analytics._client.close()
    finally:
        admin = clickhouse_connect.get_client(host=CH_HOST, port=CH_PORT, username=CH_USER, password=CH_PASSWORD)
        try:
            admin.command(f"DROP DATABASE IF EXISTS {database}")
        finally:
            admin.close()


def view(client, path, user_agent, ip="203.0.113.1", **extra):
    body = {"path": path, "title": extra.pop("title", path), **extra}
    import json
    response = client.post(
        "/api/analytics/collect",
        content=json.dumps(body),
        headers={"User-Agent": user_agent, "Content-Type": "text/plain", "X-Forwarded-For": ip},
    )
    assert response.status_code == 204


@needs_clickhouse
def test_page_views_and_searches_reach_the_dashboard(clickhouse, monkeypatch):
    client, headers = clickhouse

    view(client, "/blog/hello?utm=x", CHROME, title="Hello", referrer="https://www.google.com/search")
    view(client, "/blog/hello", CHROME, title="Hello, world", referrer="http://testserver/")
    view(client, "/", IPHONE, referrer="https://news.ycombinator.com/")
    view(client, "/", GOOGLEBOT)  # bots are not counted
    # rejected: not a path
    client.post("/api/analytics/collect", content='{"path": "https://evil"}', headers={"User-Agent": CHROME})
    client.post("/api/analytics/collect", content="not json", headers={"User-Agent": CHROME})

    locale = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": "en", "name": "English", "native_name": "English", "is_default": True},
    )
    assert locale.status_code == 201

    async def setup_content_indexes(index_names):
        pass

    async def search_content(query, index_names, filters=None, sort=None, limit=20, offset=0, hybrid=None):
        return {"hits": [], "estimatedTotalHits": 0 if query == "nothing" else 3, "processingTimeMs": 1}

    monkeypatch.setattr("app.api.search.setup_content_indexes", setup_content_indexes)
    monkeypatch.setattr("app.api.search.search_content", search_content)
    assert client.post("/api/i18n/locales", headers=headers, json={
        "code":"ru", "name":"Russian", "native_name":"Русский"
    }).status_code == 201
    for query in ("Zebra", "zebra ", "nothing"):
        params = {"q":query}
        if query == "zebra ":
            params["locale"] = "ru"
        response = client.get("/api/search", params=params, headers={"User-Agent": CHROME})
        assert response.status_code == 200, response.text
    next_page = client.get("/api/search", params={"q": "zebra", "offset": 20}, headers={"User-Agent": CHROME})
    assert next_page.status_code == 200, next_page.text
    for privacy in ("DNT", "Sec-GPC"):
        opted_out = client.get(
            "/api/search", params={"q": "private"}, headers={"User-Agent": CHROME, privacy: "1"}
        )
        assert opted_out.status_code == 200
    editor = client.get("/api/search", params={"q": "draft"}, headers={**headers, "User-Agent": CHROME})
    assert editor.status_code == 200, editor.text

    response = client.get("/api/analytics/summary", params={"days": 7}, headers=headers)
    assert response.status_code == 200
    report = response.json()

    assert report["enabled"] is True
    assert report["totals"] == {"pageviews": 3, "visitors": 2}
    assert report["previous"] == {"pageviews": 0, "visitors": 0}
    assert len(report["daily"]) == 7
    assert report["daily"][-1]["pageviews"] == 3
    pages = {page["path"]: page for page in report["pages"]}
    assert pages["/blog/hello"]["pageviews"] == 2
    assert pages["/blog/hello"]["title"] == "Hello, world"  # the latest title
    assert {r["name"] for r in report["referrers"]} == {"google.com", "news.ycombinator.com"}
    assert {d["name"]: d["pageviews"] for d in report["devices"]} == {"desktop": 2, "mobile": 1}
    samples = analytics._client.query(
        f"SELECT locale, count() FROM {analytics._db()}.search_queries GROUP BY locale ORDER BY locale"
    ).result_rows
    assert samples == [("en", 2), ("ru", 1)]
    assert report["searches"][0] == {"query": "zebra", "searches": 2, "avg_results": 3.0}
    assert report["searches_without_results"] == [{"query": "nothing", "searches": 1}]

    live = client.get("/api/analytics/realtime", headers=headers).json()
    assert live["visitors"] == 2 and live["pageviews"] == 3


@needs_clickhouse
def test_events_wait_while_clickhouse_is_down(clickhouse, monkeypatch):
    client, headers = clickhouse
    down = analytics._settings.model_copy(update={"clickhouse_port": 9})
    monkeypatch.setattr(analytics, "_settings", down)

    view(client, "/", CHROME)
    assert client.get("/api/analytics/summary", headers=headers).status_code == 503
    assert len(analytics._page_views) == 1  # kept for later

    up = down.model_copy(update={"clickhouse_port": CH_PORT})
    monkeypatch.setattr(analytics, "_settings", up)
    monkeypatch.setattr(analytics, "_next_attempt", 0.0)
    assert asyncio.run(analytics.flush()) == 1
    assert analytics._page_views == []
    assert client.get("/api/analytics/summary", headers=headers).json()["totals"]["pageviews"] == 1


@pytest.mark.parametrize("failure", [False, True])
def test_arrivals_during_insert_are_not_removed_with_sent_rows(monkeypatch, failure):
    monkeypatch.setattr(analytics, "MAX_BUFFER", 3)
    monkeypatch.setattr(analytics, "_dropped_events", 0)
    monkeypatch.setattr(analytics, "_page_views", [[1], [2], [3]])
    monkeypatch.setattr(analytics, "_searches", [])
    monkeypatch.setattr(analytics, "_client_lock", asyncio.Lock())
    monkeypatch.setattr(analytics, "_client", None)
    monkeypatch.setattr(analytics, "_db", lambda: "test")
    entered = threading.Event()
    resume = threading.Event()

    def insert(table, rows, column_names):
        assert rows == [[1], [2], [3]]
        entered.set()
        assert resume.wait(5)
        if failure:
            raise RuntimeError("temporary outage")

    async def connect():
        return SimpleNamespace(insert=insert, close=lambda: None)

    monkeypatch.setattr(analytics, "_ensure_client", connect)

    async def run():
        task = asyncio.create_task(analytics.flush())
        assert await asyncio.to_thread(entered.wait, 5)
        analytics._push(analytics._page_views, [4])
        analytics._push(analytics._page_views, [5])
        resume.set()
        assert await task == (0 if failure else 3)

    asyncio.run(run())
    assert analytics._page_views == ([[3], [4], [5]] if failure else [[4], [5]])
    assert analytics.buffer_status()["dropped"] == (2 if failure else 0)


@needs_clickhouse
def test_shutdown_during_first_connection_drains_queued_views(clickhouse, monkeypatch):
    entered, resume = threading.Event(), threading.Event()
    connect = analytics._connect_sync

    def delayed_connect():
        entered.set()
        assert resume.wait(10)
        return connect()

    monkeypatch.setattr(analytics, "_connect_sync", delayed_connect)
    monkeypatch.setattr(analytics, "_client_lock", asyncio.Lock())
    monkeypatch.setattr(analytics, "_form_events", [])

    async def run():
        await asyncio.wait_for(analytics.init_analytics(analytics._settings), 2)
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            assert analytics.record_page_view(path="/startup", title="", referrer=None, site_host="test",
                                              ip="203.0.113.1", user_agent=CHROME)
        finally:
            stopping = asyncio.create_task(analytics.close_analytics())
            await asyncio.sleep(0)  # Cancel the background waiter while connect() is blocked.
            resume.set()
            await stopping

    asyncio.run(run())
    assert analytics._client is None
    assert analytics._flusher is None
    assert analytics.buffer_status()["queued"] == 0
    conn = clickhouse_connect.get_client(host=CH_HOST, port=CH_PORT, username=CH_USER, password=CH_PASSWORD)
    try:
        assert conn.query(f"SELECT path FROM {analytics._db()}.page_views").result_rows == [("/startup",)]
    finally:
        conn.close()


@needs_clickhouse
def test_disconnected_waiter_does_not_duplicate_real_clickhouse_rows(clickhouse, monkeypatch):
    """Cancel after ClickHouse commits, before the worker can return to the event loop."""
    conn = analytics._connect_sync()
    committed, resume = threading.Event(), threading.Event()

    def insert(table, rows, column_names):
        conn.insert(table, rows, column_names=column_names)
        if not committed.is_set():
            committed.set()
            assert resume.wait(10)

    monkeypatch.setattr(analytics, "_client", SimpleNamespace(insert=insert, close=conn.close))
    monkeypatch.setattr(analytics, "_client_lock", asyncio.Lock())
    monkeypatch.setattr(analytics, "_form_events", [])

    async def run():
        assert analytics.record_page_view(path="/first", title="", referrer=None, site_host="test",
                                          ip="203.0.113.1", user_agent=CHROME)
        task = asyncio.create_task(analytics.flush())
        try:
            assert await asyncio.to_thread(committed.wait, 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, 2)
            assert analytics.record_page_view(path="/second", title="", referrer=None, site_host="test",
                                              ip="203.0.113.1", user_agent=CHROME)
        finally:
            resume.set()
        await analytics.flush()

    try:
        asyncio.run(run())
        rows = conn.query(f"SELECT path, count() FROM {analytics._db()}.page_views GROUP BY path ORDER BY path")
        assert rows.result_rows == [("/first", 1), ("/second", 1)]
    finally:
        analytics._client = None
        conn.close()


@needs_clickhouse
def test_historical_search_locale_stays_unknown(clickhouse):
    db = analytics._db()
    conn = analytics._connect_sync()
    try:
        conn.command(f"ALTER TABLE {db}.search_queries DROP COLUMN locale")
        conn.command(f"INSERT INTO {db}.search_queries (timestamp,query,results) VALUES (now(),'old',2)")
        for statement in analytics._schema(db, 30):
            conn.command(statement)
        assert conn.query(f"SELECT query,locale FROM {db}.search_queries").result_rows == [("old", "")]
    finally:
        conn.close()
