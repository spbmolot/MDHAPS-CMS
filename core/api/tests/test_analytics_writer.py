"""ClickHouse cancellation, retry and UTC boundary checks with no network access."""

import asyncio
import threading
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from app.config import get_settings
from app.core import analytics


@pytest.fixture
def writer(monkeypatch):
    client = Mock()
    settings = get_settings().model_copy(update={"clickhouse_host": "isolated.invalid"})
    monkeypatch.setattr(analytics, "_settings", settings)
    monkeypatch.setattr(analytics, "_connect_sync", lambda: client)
    monkeypatch.setattr(analytics, "_client", client)
    monkeypatch.setattr(analytics, "_client_lock", asyncio.Lock())
    monkeypatch.setattr(analytics, "_next_attempt", 0.0)
    monkeypatch.setattr(analytics, "_flusher", None)
    monkeypatch.setattr(analytics, "_page_views", [])
    monkeypatch.setattr(analytics, "_searches", [])
    monkeypatch.setattr(analytics, "_form_events", [])
    return client


def queue(path):
    return analytics.record_page_view(
        path=path, title="", referrer=None, site_host="test", ip="127.0.0.1", user_agent="Chrome"
    )


async def test_unavailable_clickhouse_does_not_delay_api_startup(writer, monkeypatch):
    entered, resume = threading.Event(), threading.Event()

    def connect():
        entered.set()
        assert resume.wait(10)
        raise OSError("temporarily unavailable")

    monkeypatch.setattr(analytics, "_client", None)
    monkeypatch.setattr(analytics, "_connect_sync", connect)
    startup = asyncio.create_task(analytics.init_analytics(analytics._settings))
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        assert startup.done(), "API startup is waiting for an optional integration"
        assert queue("/during-startup")
        resume.set()
        with pytest.raises(analytics.AnalyticsUnavailable):
            await asyncio.wait_for(analytics.realtime(5), 2)
        assert analytics.buffer_status()["queued"] == 1
        monkeypatch.setattr(analytics, "_connect_sync", lambda: writer)
        monkeypatch.setattr(analytics, "_next_attempt", 0.0)
        assert await analytics.flush() == 1
    finally:
        resume.set()
        await startup
        await analytics.close_analytics()
    writer.insert.assert_called_once()
    writer.close.assert_called_once()


@pytest.mark.parametrize("shutdown", [False, True])
async def test_cancelled_insert_does_not_replay_a_committed_batch(writer, shutdown):
    entered, resume = threading.Event(), threading.Event()

    def insert(*args, **kwargs):
        entered.set()
        assert resume.wait(10)

    writer.insert.side_effect = insert
    assert queue("/first")
    pending = asyncio.create_task(analytics.flush())
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        assert queue("/next")  # Collection must not wait for ClickHouse.
        if shutdown:
            analytics._flusher = pending
            stopping = asyncio.create_task(analytics.close_analytics())
        else:
            pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(pending, 2)
    finally:
        resume.set()
    if shutdown:
        await stopping
        writer.close.assert_called_once()
    else:
        await analytics.flush()
    batches = [[row[2] for row in call.args[1]] for call in writer.insert.call_args_list]
    assert batches == [["/first"], ["/next"]]
    assert analytics.buffer_status()["queued"] == 0


async def test_cancelled_report_keeps_the_session_until_its_thread_returns(writer):
    entered, resume = threading.Event(), threading.Event()

    def report(*args):
        entered.set()
        assert resume.wait(10)

    pending = asyncio.create_task(analytics._report(report))
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(pending, 2)
        assert queue("/during-query")
        busy = analytics._client_lock.locked()
    finally:
        resume.set()
    assert await analytics.flush() == 1
    assert busy, "A cancelled request must not free the shared session early"


async def test_slow_insert_is_visible_and_waiting_report_has_a_deadline(writer, monkeypatch):
    entered, resume = threading.Event(), threading.Event()

    def insert(*args, **kwargs):
        entered.set()
        assert resume.wait(10)

    writer.insert.side_effect = insert
    assert queue("/slow")
    pending = asyncio.create_task(analytics.flush())
    report = Mock()
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        assert analytics.buffer_status()["queued"] == 1
        monkeypatch.setattr(analytics, "REPORT_TIMEOUT_SECONDS", 0.05)
        with pytest.raises(analytics.AnalyticsUnavailable):
            await asyncio.wait_for(analytics._report(report), 2)
        assert queue("/still-accepting")
        assert analytics.buffer_status()["queued"] == 2
    finally:
        resume.set()
    assert await pending == 1
    assert await analytics.flush() == 1
    report.assert_not_called()


async def test_cancelled_insert_that_really_failed_is_retried_in_order(writer):
    entered, resume = threading.Event(), threading.Event()

    def fail(*args, **kwargs):
        entered.set()
        assert resume.wait(10)
        raise OSError("unavailable")

    writer.insert.side_effect = fail
    assert queue("/failed")
    pending = asyncio.create_task(analytics.flush())
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(pending, 2)
        assert queue("/next")
        writer.insert.side_effect = None
    finally:
        resume.set()
    assert await analytics.flush() == 2
    assert [row[2] for row in writer.insert.call_args.args[1]] == ["/failed", "/next"]
    assert analytics.buffer_status()["queued"] == 0


async def test_failed_batch_cannot_be_omitted_from_a_report(writer):
    assert queue("/pending")
    writer.insert.side_effect = [OSError("temporarily offline"), None]
    report = Mock(return_value={"pageviews": 1})
    with pytest.raises(analytics.AnalyticsUnavailable):
        await analytics._report(report)
    report.assert_not_called()
    assert analytics.buffer_status()["queued"] == 1
    assert await analytics._report(report) == {"pageviews": 1}
    assert writer.insert.call_count == 2
    assert analytics.buffer_status()["queued"] == 0


def test_visitor_day_matches_the_recorded_utc_timestamp(writer, monkeypatch):
    stamp = datetime(2020, 1, 1, 23, 59, 59, 999999, tzinfo=UTC)
    monkeypatch.setattr(analytics, "_now", lambda: stamp)
    assert queue("/")
    analytics.record_search(
        query="garden", results=1, locale="en", ip="127.0.0.1", user_agent="Chrome"
    )
    visitor = analytics.visitor_id(
        "127.0.0.1", "Chrome", analytics._settings.secret_key, stamp.date()
    )
    for rows in (analytics._page_views, analytics._searches):
        assert rows[0][:2] == [stamp, visitor]
