"""Visitor analytics in ClickHouse: page views, searches and form events.

Off unless CLICKHOUSE_HOST is set. Events are buffered in memory and written in
batches every few seconds, so a slow or stopped ClickHouse never delays a
request; if it is down, events wait in the buffer (up to MAX_BUFFER, then the
oldest are dropped) and the connection is retried.

No raw IP addresses, cookies or form answers. Search terms and page titles may
contain personal information. A visitor key is derived from IP + user agent
and changes daily (UTC). Form attempts are independent of visitor keys.
"""

import asyncio
import hashlib
import hmac
import re
import time
from collections.abc import Callable, Coroutine
from contextvars import ContextVar
from datetime import UTC, date, datetime
from threading import Event
from typing import Any, TypeVar
from urllib.parse import urlsplit

import clickhouse_connect
from clickhouse_connect.driver.client import Client

from app.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)

RECONNECT_SECONDS = 30
REPORT_TIMEOUT_SECONDS = 30
MAX_BUFFER = 50_000
_dropped_events = 0
_in_flight = 0

PAGE_VIEW_COLUMNS = ["timestamp", "visitor_id", "path", "title", "referrer_domain", "device", "browser", "os", "locale"]
SEARCH_COLUMNS = ["timestamp", "visitor_id", "query", "results", "locale"]
FORM_EVENT_COLUMNS = ["timestamp", "attempt", "slug", "version", "locale", "event", "field", "source"]

_client: Client | None = None
_settings: Settings | None = None
_next_attempt = 0.0
_page_views: list[list[Any]] = []
_searches: list[list[Any]] = []
_form_events: list[list[Any]] = []
_flusher: asyncio.Task | None = None
# clickhouse_connect rejects concurrent operations in the same session.
_client_lock = asyncio.Lock()
_active_io: asyncio.Task | None = None
# asyncio.to_thread copies the context into each synchronous report. Cancelling
# one HTTP request must never cancel another reader or an in-flight insert.
_stop_reading: ContextVar[Event | None] = ContextVar("analytics_stop_reading", default=None)
T = TypeVar("T")


def analytics_enabled(settings: Settings | None = None) -> bool:
    settings = settings or _settings
    return bool(settings and settings.clickhouse_host)


# ---------- visitors and user agents ----------

_BOT = re.compile(r"bot|crawl|spider|slurp|facebookexternalhit|preview|headless|lighthouse|"
                  r"curl|wget|python|httpx|go-http|java/|okhttp|axios|node-fetch", re.I)


def is_bot(user_agent: str) -> bool:
    return not user_agent or bool(_BOT.search(user_agent))


def parse_user_agent(user_agent: str) -> tuple[str, str, str]:
    """(device, browser, os) from a User-Agent header; coarse on purpose."""
    ua = user_agent or ""
    if re.search(r"iPad|Tablet", ua) or ("Android" in ua and "Mobile" not in ua):
        device = "tablet"
    elif re.search(r"Mobi|iPhone|Android", ua):
        device = "mobile"
    else:
        device = "desktop"

    for name, pattern in (("Edge", r"Edg/"), ("Opera", r"OPR/|Opera"), ("Yandex", r"YaBrowser/"),
                          ("Samsung Internet", r"SamsungBrowser/"), ("Firefox", r"Firefox/|FxiOS/"),
                          ("Chrome", r"Chrome/|CriOS/"), ("Safari", r"Safari/")):
        if re.search(pattern, ua):
            browser = name
            break
    else:
        browser = "Other"

    for name, pattern in (("Windows", r"Windows"), ("Android", r"Android"), ("iOS", r"iPhone|iPad|iPod"),
                          ("macOS", r"Mac OS X|Macintosh"), ("Linux", r"Linux|X11")):
        if re.search(pattern, ua):
            os_name = name
            break
    else:
        os_name = "Other"
    return device, browser, os_name


def visitor_id(ip: str, user_agent: str, secret: str, day: date | None = None) -> int:
    """Daily visitor key: the same person on the same day, not reversible to the IP."""
    day = day or datetime.now(UTC).date()
    digest = hashlib.blake2b(
        f"{day.isoformat()}|{ip}|{user_agent}".encode(),
        key=hashlib.sha256(secret.encode()).digest(),
        digest_size=8,
    ).digest()
    return int.from_bytes(digest, "big")


def referrer_domain(referrer: str | None, site_host: str | None) -> str:
    """Host of an external referrer; '' for direct visits and links within the site."""
    if not referrer:
        return ""
    try:
        host = (urlsplit(referrer).hostname or "").lower()
    except ValueError:
        return ""
    if host.startswith("www."):
        host = host[4:]
    site = (site_host or "").split(":")[0].lower().removeprefix("www.")
    return "" if not host or host == site else host[:200]


# ---------- recording ----------

def _now() -> datetime:
    return datetime.now(UTC)


def _trim(buffer: list[list[Any]]) -> None:
    global _dropped_events
    if len(buffer) > MAX_BUFFER:
        _dropped_events += len(buffer) - MAX_BUFFER
        del buffer[: len(buffer) - MAX_BUFFER]


def _push(buffer: list[list[Any]], row: list[Any]) -> None:
    buffer.append(row)
    _trim(buffer)


def buffer_status() -> dict[str, int]:
    queued = _in_flight + len(_page_views) + len(_searches) + len(_form_events)
    return {"queued": queued, "dropped": _dropped_events}


def record_page_view(*, path: str, title: str, referrer: str | None, site_host: str | None,
                     ip: str, user_agent: str, locale: str = "") -> bool:
    """Queue a page view; False if analytics is off or the visitor is a bot."""
    if not analytics_enabled() or is_bot(user_agent):
        return False
    device, browser, os_name = parse_user_agent(user_agent)
    stamp = _now()
    _push(_page_views, [
        stamp, visitor_id(ip, user_agent, _settings.secret_key, stamp.date()), path, title,
        referrer_domain(referrer, site_host), device, browser, os_name, locale,
    ])
    return True


def record_search(*, query: str, results: int, locale: str, ip: str, user_agent: str) -> None:
    if not analytics_enabled() or is_bot(user_agent):
        return
    stamp = _now()
    _push(_searches, [stamp, visitor_id(ip, user_agent, _settings.secret_key, stamp.date()),
                      query.strip().lower()[:200], max(0, int(results)), locale])


def form_source(raw: str) -> str:
    """Allow only internal public slugs. Reject full URLs, queries, tokens and fragments."""
    if len(raw) > 512 or not re.fullmatch(r"/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]*", raw):
        return ""
    if set(raw.lower().split("/")) & {"api", "admin", "preview", "forms", "_next", "uploads"}:
        return ""
    return raw


def record_form_event(*, token: str, slug: str, version: int, locale: str,
                      event: str, field: str = "", source: str = "") -> None:
    """Join only the events of one anonymous challenge, never a lead or visitor."""
    if not analytics_enabled():
        return
    try:
        attempt = hmac.digest(_settings.secret_key.encode(), b"form:" + token.encode(), "sha256").hex()
        _push(_form_events, [_now(), attempt, slug, version, locale, event, field, form_source(source)])
    except Exception:  # Never turn a committed lead into a failed submission or log the challenge.
        logger.warning("Analytics form event discarded", event_kind=event)


# ---------- ClickHouse ----------

def _db() -> str:
    name = _settings.clickhouse_database
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"CLICKHOUSE_DATABASE: letters, digits and '_' only, got {name!r}")
    return name


def _schema(db: str, retention_days: int) -> list[str]:
    ttl = f"TTL date + INTERVAL {int(retention_days)} DAY"
    return [
        f"CREATE DATABASE IF NOT EXISTS {db}",
        f"""CREATE TABLE IF NOT EXISTS {db}.page_views (
            timestamp DateTime64(3, 'UTC'),
            date Date DEFAULT toDate(timestamp),
            visitor_id UInt64,
            path String,
            title String,
            referrer_domain LowCardinality(String),
            device LowCardinality(String),
            browser LowCardinality(String),
            os LowCardinality(String),
            locale LowCardinality(String) DEFAULT ''
        ) ENGINE = MergeTree PARTITION BY toYYYYMM(date) ORDER BY (date, path) {ttl}""",
        f"""CREATE TABLE IF NOT EXISTS {db}.form_events (
            timestamp DateTime64(3, 'UTC'),
            date Date DEFAULT toDate(timestamp),
            attempt String,
            slug String,
            version UInt32,
            locale LowCardinality(String),
            event LowCardinality(String),
            field String,
            source String
        ) ENGINE = MergeTree PARTITION BY toYYYYMM(date) ORDER BY (date, slug, attempt, timestamp) {ttl}""",
        f"""CREATE TABLE IF NOT EXISTS {db}.search_queries (
            timestamp DateTime64(3, 'UTC'),
            date Date DEFAULT toDate(timestamp),
            visitor_id UInt64,
            query String,
            results UInt32,
            locale LowCardinality(String) DEFAULT ''
        ) ENGINE = MergeTree PARTITION BY toYYYYMM(date) ORDER BY (date, query) {ttl}""",
        # Leave the locale of historical searches and page views unknown.
        f"ALTER TABLE {db}.page_views ADD COLUMN IF NOT EXISTS locale LowCardinality(String) DEFAULT ''",
        f"ALTER TABLE {db}.search_queries ADD COLUMN IF NOT EXISTS locale LowCardinality(String) DEFAULT ''",
        # a changed ANALYTICS_RETENTION_DAYS applies to existing tables too
        f"ALTER TABLE {db}.page_views MODIFY {ttl}",
        f"ALTER TABLE {db}.search_queries MODIFY {ttl}",
        f"ALTER TABLE {db}.form_events MODIFY {ttl}",
    ]


def _connect_sync() -> Client:
    s = _settings
    client = clickhouse_connect.get_client(
        host=s.clickhouse_host, port=s.clickhouse_port, username=s.clickhouse_user,
        password=s.clickhouse_password, secure=s.clickhouse_secure,
        connect_timeout=5, send_receive_timeout=30,
    )
    try:
        for statement in _schema(_db(), s.analytics_retention_days):
            client.command(statement)
    except Exception:
        client.close()
        raise
    return client


async def _ensure_client() -> Client | None:
    """Connect (and create the tables) if not yet; retried at most every 30 seconds."""
    global _client, _next_attempt
    if _client is not None:
        return _client
    if not analytics_enabled() or time.monotonic() < _next_attempt:
        return None
    _next_attempt = time.monotonic() + RECONNECT_SECONDS
    try:
        _client = await asyncio.to_thread(_connect_sync)
        logger.info("ClickHouse connected", host=_settings.clickhouse_host, database=_settings.clickhouse_database)
    except Exception as e:  # noqa: BLE001
        logger.warning("ClickHouse unavailable, analytics events are kept in memory", error=type(e).__name__)
    return _client


async def _serialized(operation: Callable[[], Coroutine[Any, Any, T]]) -> T:
    """A cancelled waiter cannot stop a thread that is already using ClickHouse.

    Waiters can leave the queue immediately. Once started, the task owns the
    session until it has accounted for the insert or finished the query.
    """
    global _active_io
    lock = _client_lock
    await lock.acquire()

    def finished(task: asyncio.Task) -> None:
        global _active_io
        _active_io = None
        lock.release()
        if not task.cancelled():
            task.exception()  # Retrieve errors even if the caller already disconnected.

    try:
        _active_io = asyncio.create_task(operation())
    except BaseException:
        lock.release()
        raise
    _active_io.add_done_callback(finished)
    return await asyncio.shield(_active_io)


async def _write_buffers(client: Client, *, for_report: bool = False) -> int:
    global _client, _in_flight
    written = 0
    for table, buffer, columns in (("page_views", _page_views, PAGE_VIEW_COLUMNS),
                                   ("search_queries", _searches, SEARCH_COLUMNS),
                                   ("form_events", _form_events, FORM_EVENT_COLUMNS)):
        if not buffer:
            continue
        # _push may trim the oldest rows while the thread is writing.
        rows = buffer[:]
        buffer.clear()
        _in_flight = len(rows)
        try:
            await asyncio.to_thread(client.insert, f"{_db()}.{table}", rows, column_names=columns)
        except Exception as e:  # noqa: BLE001 - keep the rows and reconnect later
            buffer[:0] = rows
            _trim(buffer)
            _client = None
            _in_flight = 0
            logger.warning("ClickHouse insert failed, will retry", table=table, rows=len(rows), error=type(e).__name__)
            try:
                await asyncio.to_thread(client.close)
            except Exception as close_error:
                logger.warning("Closing failed ClickHouse client", error=type(close_error).__name__)
            if for_report:
                # Do not reconnect and generate a snapshot missing the failed batch.
                raise AnalyticsUnavailable from e
            break
        finally:
            _in_flight = 0
        written += len(rows)
    return written


async def _flush_locked() -> int:
    if not (_page_views or _searches or _form_events):
        return 0
    client = await _ensure_client()
    return await _write_buffers(client) if client is not None else 0


async def flush() -> int:
    """Write the buffered events; returns how many were written."""
    return await _serialized(_flush_locked)


async def _flush_loop() -> None:
    # Prepare the tables eagerly without holding up unrelated API routes while
    # the optional analytics server connects. The first report shares this lock.
    await _serialized(_ensure_client)
    while True:
        await asyncio.sleep(_settings.analytics_flush_seconds)
        try:
            await flush()
        except Exception as e:  # noqa: BLE001 - the loop must survive anything
            logger.error("Analytics flush failed", error=type(e).__name__)


async def init_analytics(settings: Settings) -> None:
    """Start the background writer; ClickHouse itself may come up later."""
    global _settings, _next_attempt, _flusher
    _settings = settings
    _next_attempt = 0.0
    if not analytics_enabled(settings):
        logger.info("Analytics is off (CLICKHOUSE_HOST is not set)")
        return
    _flusher = asyncio.create_task(_flush_loop())


async def close_analytics() -> None:
    global _flusher
    if _flusher is not None:
        _flusher.cancel()
        await asyncio.gather(_flusher, return_exceptions=True)
        _flusher = None
    await _serialized(_drain_and_close)


async def _drain_and_close() -> None:
    global _client
    if analytics_enabled():
        try:
            await _flush_locked()
        except Exception as e:  # noqa: BLE001
            logger.warning("Analytics flush failed at shutdown", error=type(e).__name__)
        if queued := buffer_status()["queued"]:
            logger.warning("Analytics events still queued at shutdown", rows=queued)
    client, _client = _client, None
    if client is not None:
        await asyncio.to_thread(client.close)


# ---------- reports ----------

class AnalyticsUnavailable(Exception):
    """ClickHouse is configured but cannot be reached."""


def _rows(client: Client, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    stopped = _stop_reading.get()
    if stopped is not None and stopped.is_set():
        raise AnalyticsUnavailable
    result = client.query(sql, parameters=params)
    return [dict(zip(result.column_names, row, strict=False)) for row in result.result_rows]


def _summary_sync(client: Client, db: str, days: int) -> dict[str, Any]:
    p = {"days": days}
    period = "date > toDate(now('UTC')) - {days:UInt32}"
    previous = "date > toDate(now('UTC')) - 2 * {days:UInt32} AND date <= toDate(now('UTC')) - {days:UInt32}"

    def totals(where: str) -> dict[str, int]:
        [row] = _rows(client, f"SELECT count() AS pageviews, uniq(visitor_id) AS visitors "
                              f"FROM {db}.page_views WHERE {where}", p)
        return {"pageviews": int(row["pageviews"]), "visitors": int(row["visitors"])}

    daily = _rows(client, f"""
        SELECT date, count() AS pageviews, uniq(visitor_id) AS visitors
        FROM {db}.page_views WHERE {period}
        GROUP BY date
        ORDER BY date WITH FILL FROM toDate(now('UTC')) - {{days:UInt32}} + 1 TO toDate(now('UTC')) + 1""", p)

    def top(column: str, where: str = "1", limit: int = 10) -> list[dict[str, Any]]:
        return _rows(client, f"""
            SELECT {column} AS name, count() AS pageviews, uniq(visitor_id) AS visitors
            FROM {db}.page_views WHERE {period} AND {where}
            GROUP BY name ORDER BY pageviews DESC LIMIT {limit}""", p)

    pages = _rows(client, f"""
        SELECT path, argMax(title, timestamp) AS title, count() AS pageviews, uniq(visitor_id) AS visitors
        FROM {db}.page_views WHERE {period}
        GROUP BY path ORDER BY pageviews DESC LIMIT 10""", p)
    searches = _rows(client, f"""
        SELECT query, count() AS searches, round(avg(results), 1) AS avg_results
        FROM {db}.search_queries WHERE {period}
        GROUP BY query ORDER BY searches DESC LIMIT 10""", p)
    not_found = _rows(client, f"""
        SELECT query, count() AS searches
        FROM {db}.search_queries WHERE {period} AND results = 0
        GROUP BY query ORDER BY searches DESC LIMIT 10""", p)

    return {
        "enabled": True,
        "days": days,
        "totals": totals(period),
        "previous": totals(previous),
        "daily": [{"date": row["date"].isoformat(), "pageviews": int(row["pageviews"]),
                   "visitors": int(row["visitors"])} for row in daily],
        "pages": [{**row, "pageviews": int(row["pageviews"]), "visitors": int(row["visitors"])} for row in pages],
        "referrers": [{**row, "pageviews": int(row["pageviews"]), "visitors": int(row["visitors"])}
                      for row in top("referrer_domain", "referrer_domain != ''")],
        "devices": [{**row, "pageviews": int(row["pageviews"]), "visitors": int(row["visitors"])}
                    for row in top("device")],
        "browsers": [{**row, "pageviews": int(row["pageviews"]), "visitors": int(row["visitors"])}
                     for row in top("browser", limit=6)],
        "searches": [{"query": r["query"], "searches": int(r["searches"]), "avg_results": float(r["avg_results"])}
                     for r in searches],
        "searches_without_results": [{"query": r["query"], "searches": int(r["searches"])} for r in not_found],
    }


def _realtime_sync(client: Client, db: str, minutes: int) -> dict[str, Any]:
    [row] = _rows(client, f"""
        SELECT uniq(visitor_id) AS visitors, count() AS pageviews
        FROM {db}.page_views
        WHERE date >= toDate(now('UTC')) - 1 AND timestamp > now('UTC') - INTERVAL {{minutes:UInt32}} MINUTE""",
        {"minutes": minutes})
    return {"enabled": True, "minutes": minutes, "visitors": int(row["visitors"]),
            "pageviews": int(row["pageviews"])}


async def _report(fn, *args: Any) -> dict[str, Any]:
    if not analytics_enabled():
        return {"enabled": False}

    started = time.monotonic()
    stopped = Event()
    stage = "waiting"

    async def read():
        nonlocal stage
        if stopped.is_set():
            raise AnalyticsUnavailable
        stage = "connecting"
        client = await _ensure_client()
        if client is None or stopped.is_set():
            raise AnalyticsUnavailable
        stage = "writing"
        await _write_buffers(client, for_report=True)
        if stopped.is_set():
            raise AnalyticsUnavailable
        stage = "reading"
        token = _stop_reading.set(stopped)
        try:
            return await asyncio.to_thread(fn, client, _db(), *args)
        finally:
            _stop_reading.reset(token)

    deadline = asyncio.timeout(REPORT_TIMEOUT_SECONDS)
    try:
        async with deadline:
            return await _serialized(read)
    except AnalyticsUnavailable:
        raise
    except Exception as e:
        logger.error(
            "Analytics report timed out" if deadline.expired() else "Analytics query failed",
            error=type(e).__name__, stage=stage, elapsed_ms=round((time.monotonic() - started) * 1000),
        )
        raise AnalyticsUnavailable from e
    finally:
        # The current operation still owns the session. Stop between queries
        # instead of starting the rest of a report that nobody is waiting for.
        stopped.set()


async def summary(days: int) -> dict[str, Any]:
    return await _report(_summary_sync, days)


async def realtime(minutes: int) -> dict[str, Any]:
    return await _report(_realtime_sync, minutes)
