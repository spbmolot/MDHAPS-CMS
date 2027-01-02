"""Delivery acknowledgements and ClickHouse records are independent evidence."""

import asyncio

import httpx
import pytest

import scale_mixed
from scale_scenario import SITE, Timings, transport_codes, visitor_client


def test_idle_visitor_connection_retires_before_public_api_close(monkeypatch):
    def options(**kwargs):
        return kwargs

    monkeypatch.setattr(httpx, "AsyncClient", options)
    config = visitor_client()
    assert config["base_url"] == SITE
    assert config["trust_env"] is False
    assert config["timeout"] == 30
    limits = config["limits"]
    assert limits.max_connections == 100
    assert limits.max_keepalive_connections == 20
    assert limits.keepalive_expiry == 2


def test_failed_view_delivery_is_not_replayed_or_counted_as_an_acknowledgement():
    phase = object.__new__(scale_mixed.MixedPhase)
    phase.confirmed_views = set()
    phase.token = "test"
    metrics = Timings()
    attempts = []

    async def broken(request):
        attempts.append(request.method)
        try:
            raise ConnectionAbortedError(10053, "private socket details")
        except OSError as exc:
            raise httpx.ReadError("private request URL", request=request) from exc

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(broken)) as client:
            await metrics.timed(
                "collect", phase.collect, client, "/en/blog/test", "en", 1
            )

    asyncio.run(run())
    assert attempts == ["POST"]
    assert phase.confirmed_views == set()
    result = metrics.results()["collect"]
    assert result["count"] == result["errors"] == 1
    assert result["reasons"] == {"ReadError": 1}
    assert result["error_samples"][0]["errno"] == 10053
    assert "private" not in str(result)


def test_transport_diagnostics_ignore_messages_and_cyclic_causes():
    error = httpx.ReadError("private")
    error.__cause__ = error
    assert transport_codes(error) == {}
    os_error = OSError(5, "private")
    os_error.winerror = 10054
    error.__cause__ = os_error
    assert transport_codes(error) == {"errno": 5, "winerror": 10054}
    assert transport_codes(os_error) == {}


def test_only_acknowledged_views_count_and_http_errors_keep_their_status():
    phase = object.__new__(scale_mixed.MixedPhase)
    phase.confirmed_views = set()
    phase.token = "test"
    metrics = Timings()
    statuses = iter([204, 500, 200])

    async def send(request):
        return httpx.Response(next(statuses))

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(send)) as client:
            for serial in range(3):
                await metrics.timed(
                    "collect", phase.collect, client, "/en/blog/test", "en", serial
                )

    asyncio.run(run())
    assert phase.confirmed_views == {"test-0"}
    result = metrics.results()["collect"]
    assert result["count"] == 3
    assert result["errors"] == 2
    assert result["reasons"]["http_500"] == 1


@pytest.mark.parametrize(
    ("rows", "matched", "missing", "unconfirmed", "duplicates"),
    [
        ("test-1\ntest-2\n", 2, 0, 0, 0),
        ("test-1\ntest-1\n", 1, 1, 0, 1),
        ("test-1\ntest-3\n", 1, 1, 1, 0),
        ("", 0, 2, 0, 0),
    ],
)
def test_equal_totals_do_not_hide_lost_events(
    monkeypatch, rows, matched, missing, unconfirmed, duplicates
):
    async def query(env, sql, **params):
        assert "startsWith(title, {prefix:String})" in sql
        assert params == {"param_prefix": "test-"}
        return rows

    monkeypatch.setattr(scale_mixed, "analytics_query", query)
    result = asyncio.run(scale_mixed.reconcile_views({}, "test", {"test-1", "test-2"}))
    assert result == dict(
        confirmed=2,
        matched=matched,
        missing=missing,
        unconfirmed=unconfirmed,
        duplicates=duplicates,
    )


def test_recovery_tracks_the_two_starting_backlogs_independently(monkeypatch):
    import scale_scenario as scenario

    class Queue:
        jobs = {"theme": {"t1", "t2"}, "search": {"s1"}}

        async def fetch(self, sql, channels):
            return [
                {"channel": channel, "id": key}
                for channel in channels
                for key in self.jobs[channel]
            ]

        async def fetchval(self, sql, jobs):
            return any(set(jobs) & current for current in self.jobs.values())

    async def run():
        db = Queue()
        phase = scale_mixed.MixedPhase(None, db, None, [], 100000, 1800, 1)
        pending = await phase.snapshot_backlog()
        assert phase.recovery == {"backlog": 2, "search_backlog": 1}
        db.jobs["theme"] = {"new"}
        monkeypatch.setattr(scenario, "monotonic", lambda: 103)
        await phase.observe_recovery(pending, 100)
        assert phase.recovery["recovered_s"] == 3
        assert "search_recovered_s" not in phase.recovery
        db.jobs["search"] = {"new_search"}
        monkeypatch.setattr(scenario, "monotonic", lambda: 110)
        await phase.observe_recovery(pending, 100)
        assert phase.recovery["search_recovered_s"] == 10
        assert phase.recovery["recovered_s"] == 3
        assert not pending

    asyncio.run(run())


def test_search_drain_after_sampling_records_only_an_upper_bound(monkeypatch):
    phase = scale_mixed.MixedPhase(None, None, None, [], 100000, 1800, 1)
    phase.recovery = {"search_backlog": 3, "restart_at_s": 930, "backlog": 0}
    monkeypatch.setattr(phase, "elapsed", lambda: 1803)
    phase.recovery_upper_bound("search_")
    phase.recovery_upper_bound()
    assert phase.recovery["search_recovered_s"] == 873
    assert phase.recovery["search_upper_bound"] is True
    assert "recovered_s" not in phase.recovery


def test_seo_mode_is_observed_instead_of_inferred_from_generations(monkeypatch):
    import scale_scenario as scenario

    modes = iter(["full", "incremental", "incremental"])

    async def audit(owner):
        return {"state": "ready", "generation": 7, "mode": next(modes)}

    monkeypatch.setattr(scenario, "audit", audit)
    phase = scale_mixed.MixedPhase(None, None, None, [], 100000, 1800, 1)
    for turn in range(3):
        asyncio.run(phase.monitor(None, turn))
    assert phase.seo_modes == {"full": 1, "incremental": 2}
    assert phase.audit_generations == {7}


@pytest.mark.parametrize(
    ("counts", "expected"),
    [([0], (0, 0, 0)), ([8, 3, 0], (8, 0, 2)), ([8, 6, 4, 2], (8, 2, 3))],
)
def test_post_phase_index_wait_distinguishes_backlog_and_timeout(
    monkeypatch, counts, expected
):
    pending = iter(counts)
    clock = 10

    class Queue:
        async def fetchval(self, sql):
            assert "channel='search'" in sql
            return next(pending)

    async def advance(seconds):
        nonlocal clock
        clock += seconds

    monkeypatch.setattr(scale_mixed, "monotonic", lambda: clock)
    monkeypatch.setattr(scale_mixed.asyncio, "sleep", advance)
    result = asyncio.run(scale_mixed.wait_for_index(Queue(), timeout=3))
    assert result == {
        "search_backlog_at_check": expected[0],
        "search_pending": expected[1],
        "search_drain_s": expected[2],
    }
