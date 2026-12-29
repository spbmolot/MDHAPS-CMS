"""Run against CLICKHOUSE_TEST_HOST, always in a disposable database."""

import uuid
from datetime import UTC, datetime, timedelta

import clickhouse_connect
import pytest

from app.core.analytics import FORM_EVENT_COLUMNS, _schema
from app.services.insight_metrics import metrics_sync
from tests.test_analytics import CH_HOST, CH_PASSWORD, CH_PORT, CH_USER, needs_clickhouse

pytestmark = needs_clickhouse

DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)
END = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - DAY
START = END - 7 * DAY


@pytest.fixture
def store():
    client = clickhouse_connect.get_client(
        host=CH_HOST, port=CH_PORT, username=CH_USER, password=CH_PASSWORD
    )
    db = f"mdhaps_test_{uuid.uuid4().hex}"
    try:
        for statement in _schema(db, 90):
            client.command(statement)
        yield client, db
    finally:
        client.command(f"DROP DATABASE IF EXISTS {db}")
        client.close()


def test_page_losses_totals_demand_and_localized_misses(store):
    client, db = store
    prior = START - 7 * DAY
    pages = [
        (prior - MINUTE, "/too-old", "", ""),
        (END, "/too-new", "", ""),
        *[(prior, "/gone", "Gone", "en")] * 10,
        *[(prior, "/small", "", "en")] * 9,
        *[(prior, "/service", "Old", "ru")] * 12,
        *[(START, "/service", "New", "ru")] * 6,
        *[(END - MINUTE, "/service", "Latest", "fr")] * 3,
        *[(START - MINUTE, "/stable", "", "")] * 10,
        *[(START, "/stable", "", "")] * 8,
    ]
    client.insert(f"{db}.page_views", pages, column_names=["timestamp", "path", "title", "locale"])
    client.insert(
        f"{db}.search_queries",
        [
            (START, " Цена\tУСЛУГ ", 0, "ru"),
            (START, "цена  услуг", 0, "ru"),
            (START, "цена услуг", 1, "ru"),
            (START - MINUTE, "цена услуг", 0, "ru"),
            (END - MINUTE, "цена услуг", 0, "en"),
            (END, "цена услуг", 0, "en"),
            (START, "\t  ", 0, ""),
        ],
        column_names=["timestamp", "query", "results", "locale"],
    )

    data = metrics_sync(client, db, START.date(), END.date())
    assert data["enabled"] is True
    assert (data["views"], data["previous_views"]) == (17, 41)
    limited = metrics_sync(client, db, START.date(), END.date(), compare=False)
    assert (limited["views"], limited["previous_views"], limited["declines"]) == (17, 0, [])
    service = {"path": "/service", "title": "Latest", "views": 9, "previous": 12}
    assert data["pages"] == [
        service,
        {"path": "/stable", "title": "", "views": 8, "previous": 10},
    ]
    assert data["declines"] == [
        {"path": "/gone", "title": "Gone", "views": 0, "previous": 10},
        service,
    ]
    assert data["demand"] == [
        {"path": "/stable", "locale": "", "views": 8},
        {"path": "/service", "locale": "ru", "views": 6},
        {"path": "/service", "locale": "fr", "views": 3},
    ]
    assert data["gaps"] == [
        {"query": "цена услуг", "locale": "ru", "searches": 2},
        {"query": "цена услуг", "locale": "en", "searches": 1},
    ]
    assert data["sources"] == data["funnel"] == []
    assert data["form_warnings"] == ["missing"]


def test_only_count_opens_in_window_and_last_field_of_expired_unsent_forms(store):
    client, db = store

    def event(at, attempt, action, field="", source="", version=1):
        return (at, attempt, "contact", version, "en", action, field, source)

    rows = [
        event(START - MINUTE, "outside", "open"),
        event(START, "outside", "submit"),
        event(START, "no-open", "field", "name"),
        event(START, "no-open", "submit"),
        event(START, "idle", "open"),
        event(START, "backtrack", "open", source="/docs"),
        event(START + MINUTE, "backtrack", "field", "name"),
        event(START + 2 * MINUTE, "backtrack", "field", "phone"),
        event(START + 3 * MINUTE, "backtrack", "field", "name"),
        event(START, "abandoned", "open", source="/docs"),
        event(START + MINUTE, "abandoned", "field", "name"),
        event(START, "different", "open", version=2),
        event(START + MINUTE, "different", "field", "phone", version=2),
        event(START + 2 * MINUTE, "different", "submit", version=2),
        event(END - MINUTE, "cross-midnight", "open", source="/service"),
        event(END + MINUTE, "cross-midnight", "submit"),
        event(END, "next", "open"),
        event(END + MINUTE, "next", "submit"),
    ]
    # Simulate a retry after the server accepted the first batch.
    client.insert(f"{db}.form_events", rows * 2, column_names=FORM_EVENT_COLUMNS)
    data = metrics_sync(client, db, START.date(), END.date())
    assert data["sources"] == [
        {"path": "", "opens": 2, "submits": 1},
        {"path": "/service", "opens": 1, "submits": 1},
        {"path": "/docs", "opens": 2, "submits": 0},
    ]
    assert data["form_warnings"] == ["unmatched"]
    assert data["funnel"] == [
        {
            "slug": "contact",
            "version": 1,
            "locale": "en",
            "unmatched": 1,
            "incomplete": True,
            "abandoned": 3,
            "opens": 4,
            "started": 3,
            "submits": 1,
            "pending": 0,
            "fields": [{"field": "name", "stops": 2}],
        },
        {
            "slug": "contact",
            "version": 2,
            "locale": "en",
            "unmatched": 0,
            "incomplete": False,
            "abandoned": 0,
            "opens": 1,
            "started": 1,
            "submits": 1,
            "pending": 0,
            "fields": [],
        },
    ]
    adjacent = metrics_sync(client, db, END.date(), END.date() + DAY)
    assert adjacent["sources"] == [{"path": "", "opens": 1, "submits": 1}]


def test_active_attempt_does_not_count_as_abandoned(store):
    client, db = store
    now = datetime.now(UTC)
    client.insert(
        f"{db}.form_events",
        [
            (now, "active", "contact", 1, "ru", "open", "", ""),
            (now, "active", "contact", 1, "ru", "field", "phone", ""),
        ],
        column_names=FORM_EVENT_COLUMNS,
    )
    data = metrics_sync(client, db, now.date(), now.date() + DAY)
    [row] = data["funnel"]
    assert row["pending"] == row["started"] == 1
    assert row["fields"] == []
    assert row["abandoned"] == 0 and row["incomplete"]
    assert data["form_warnings"] == ["pending"]


def test_top_limits_do_not_hide_totals_or_declines(store):
    client, db = store
    client.insert(
        f"{db}.page_views",
        [(START, f"/new/{i}") for i in range(505)]
        + [(START - DAY, f"/gone/{i}") for i in range(25)] * 10,
        column_names=["timestamp", "path"],
    )
    client.insert(
        f"{db}.form_events",
        [(START, str(i), "test", i, "en", "open", "", f"/{i}") for i in range(1, 36)],
        column_names=FORM_EVENT_COLUMNS,
    )
    result = metrics_sync(client, db, START.date(), END.date())
    assert result["views"] == 505
    assert result["previous_views"] == 250
    assert len(result["pages"]) == len(result["demand"]) == 500
    assert len(result["declines"]) == 15
    assert len(result["sources"]) == 20
    assert len(result["funnel"]) == 30
    assert result["form_warnings"] == ["truncated"]
    assert result["funnel"][0]["version"] == 35


def test_language_and_revision_never_share_an_attempt(store):
    client, db = store
    rows = []
    languages = ["en", "ru", "de", "fr", "es", "pt", "ar", "hi", "zh", "ja"]
    for locale in languages:
        for version in (1, 2):
            for number in range(3):
                # Even a repeated identifier cannot join events across revisions or languages.
                key = f"anonymous-{number}"
                rows.append((START, key, "interest", version, locale, "open", "", ""))
                if number:
                    rows.append(
                        (START + MINUTE, key, "interest", version, locale, "field", "name", "")
                    )
                if number == 1 and locale == "de" and version == 2:
                    rows.append(
                        (START + MINUTE, key, "interest", version, locale, "submit", "", "")
                    )
    client.insert(f"{db}.form_events", rows * 2, column_names=FORM_EVENT_COLUMNS)
    data = metrics_sync(client, db, START.date(), END.date())
    assert data["form_warnings"] == []
    assert len(data["funnel"]) == 20
    assert {row["locale"] for row in data["funnel"]} == set(languages)
    for row in data["funnel"]:
        assert row["opens"] == 3 and row["started"] == 2
        sent = int(row["locale"] == "de" and row["version"] == 2)
        assert row["submits"] == sent and row["abandoned"] == 3 - sent
        assert row["fields"] == [{"field": "name", "stops": 2 - sent}]
        assert not row["incomplete"]


def test_only_unmatched_events_are_marked_as_incomplete(store):
    client, db = store
    client.insert(
        f"{db}.form_events",
        [(START + MINUTE, "missing", "contact", 1, "fr", "submit", "", "")],
        column_names=FORM_EVENT_COLUMNS,
    )
    data = metrics_sync(client, db, START.date(), END.date())
    assert data["form_warnings"] == ["unmatched"] and not data["sources"]
    [row] = data["funnel"]
    assert row["unmatched"] == 1 and row["incomplete"]
    assert row["opens"] == row["abandoned"] == row["submits"] == 0
