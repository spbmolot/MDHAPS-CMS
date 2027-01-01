"""Delivery acknowledgements and ClickHouse records are independent evidence."""

import asyncio

import httpx
import pytest

import scale_mixed
from scale_scenario import Timings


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
    result = asyncio.run(
        scale_mixed.reconcile_views({}, "test", {"test-1", "test-2"})
    )
    assert result == dict(
        confirmed=2,
        matched=matched,
        missing=missing,
        unconfirmed=unconfirmed,
        duplicates=duplicates,
    )
