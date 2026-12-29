"""Editorial decisions, access control and stable weekly snapshots."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

import app.api.analytics as endpoints
from app.config import get_settings
from app.core import analytics
from app.db.core_models import Content
from app.db.models.weekly_report import WeeklyReport
from app.db.session import get_session_context
from app.services import insights, weekly_reports
from tests.test_analytics import clickhouse, needs_clickhouse  # noqa: F401
from tests.test_i18n import create_locale, create_post, create_translation
from tests.test_permissions import as_user, create_role

INSIGHTS = "/api/analytics/insights"
WEEKLY = "/api/analytics/weekly"
NOW = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)  # Monday, directly after ISO week 1


@pytest.fixture
def traffic(monkeypatch):
    calls = []
    data = {
        "enabled": True,
        "views": 108,
        "previous_views": 118,
        "pages": [
            {"path": "/ru/blog/hello", "views": 24},
            {"path": "/de/blog/hello", "views": 10},
            {"path": "/blog/hello", "views": 18},
            {"path": "/blog/secret", "views": 51},
            {"path": "/services/hello", "views": 5},
        ],
        "demand": [
            {"path": "/ru/blog/hello", "locale": "", "views": 24},
            {"path": "/de/blog/hello", "locale": "de", "views": 10},
            {"path": "/blog/hello", "locale": "en", "views": 18},
            {"path": "/blog/secret", "locale": "ru", "views": 51},
            {"path": "/services/hello", "locale": "ru", "views": 5},
        ],
        "declines": [{"path": "/old", "title": "Old", "views": 0, "previous": 10}],
        "sources": [
            {"path": "", "opens": 12, "submits": 10},
            {"path": "/about", "opens": 9, "submits": 4},
        ],
        "gaps": [{"query": "cost", "locale": "en", "searches": 4}],
        "funnel": [
            {
                "slug": "big",
                "version": 3,
                "locale": "en",
                "opens": 15,
                "started": 14,
                "submits": 12,
                "pending": 0,
                "fields": [],
            },
            {
                "slug": "contact",
                "version": 2,
                "locale": "ru",
                "opens": 6,
                "started": 6,
                "submits": 2,
                "pending": 0,
                "fields": [{"field": "phone", "stops": 4}],
            },
        ],
    }

    async def run(fn, start, end, compare):
        calls.append((start.isoformat(), end.isoformat()))
        return data

    monkeypatch.setattr(endpoints, "utc_now", lambda: NOW)
    monkeypatch.setattr(
        analytics, "_settings", get_settings().model_copy(update={"clickhouse_host": "test"})
    )
    monkeypatch.setattr(analytics, "_report", run)
    return calls, data


def catalog(api):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers)
    create_locale(client, headers, "de", "German", "Deutsch")
    post = create_post(client, headers)
    create_post(client, headers, "secret", status="draft")
    create_translation(client, headers, "hello", "de", status="published")

    async def age():
        async with get_session_context() as session:
            await session.execute(update(Content).values(updated_at=NOW - timedelta(days=92)))
            await session.commit()

    asyncio.run(age())
    return post["id"]


def test_compares_complete_days_and_only_recommends_published_material(api, traffic):
    client, headers = api
    original = catalog(api)
    calls, data = traffic
    response = client.get(INSIGHTS, params={"days": 7}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert calls == [("2025-12-29", "2026-01-05")]
    assert body["start"] == "2025-12-29" and body["end"] == "2026-01-04"
    assert not body["archived"] and "pages" not in body and "demand" not in body
    assert [(u["slug"], u["views"], u["age_days"]) for u in body["updates"]] == [("hello", 52, 92)]
    assert [
        (r["content_id"], r["locale"], r["views"], r["state"]) for r in body["translations"]
    ] == [(original, "ru", 24, "missing")]
    actions = {a["kind"]: a["index"] for a in body["recommendations"]}
    assert actions == {
        "funnel": 1,
        "gaps": 0,
        "sources": 1,
        "declines": 0,
        "translations": 0,
        "updates": 0,
    }
    # Once published, do not keep recommending this language.
    create_translation(client, headers, "hello", "ru", status="published")
    assert not client.get(INSIGHTS, headers=headers).json()["translations"]
    data.update(
        pages=[],
        demand=[],
        declines=[],
        gaps=[{"searches": 2}],
        sources=[{"path": "", "submits": 4}],
    )
    data["funnel"][1]["fields"][0]["stops"] = 1
    assert client.get(INSIGHTS, headers=headers).json()["recommendations"] == []


def test_only_complete_locales_support_form_recommendations(api, traffic):
    client, headers = api
    _, data = traffic
    contact = data["funnel"][1]
    contact.update(incomplete=True, unmatched=2)
    data["form_warnings"] = ["unmatched"]
    data["funnel"].append(
        {
            **contact,
            "locale": "ja",
            "fields": [{"field": "name", "stops": 3}],
            "incomplete": False,
            "unmatched": 0,
        }
    )
    report = client.get(WEEKLY, headers=headers).json()
    assert report["form_warnings"] == ["unmatched"]
    actions = {a["kind"]: a["index"] for a in report["recommendations"]}
    assert "sources" not in actions
    assert report["funnel"][actions["funnel"]]["locale"] == "ja"
    assert report["archived"] and report["can_forms"]


def test_legacy_snapshot_stays_immutable_and_has_no_form_advice():
    class Reader:
        def can(self, permission):
            return True

    snapshot = {
        "enabled": True,
        "funnel": [{"slug": "join", "opens": 15}],
        "sources": [{"path": "/join"}],
        "gaps": [{"query": "missing"}],
        "recommendations": [{"kind": kind, "index": 0} for kind in ("sources", "funnel", "gaps")],
    }
    report = insights.for_editor(snapshot, Reader())
    assert report["form_warnings"] == ["legacy"] and report["funnel"][0]["incomplete"]
    assert report["recommendations"] == [{"kind": "gaps", "index": 0}]
    assert len(snapshot["recommendations"]) == 3
    assert "form_warnings" not in snapshot and "incomplete" not in snapshot["funnel"][0]


def test_weekly_worker_freezes_once_and_filters_each_reader(api, traffic, monkeypatch):
    client, admin = api
    catalog(api)
    calls, data = traffic
    settings = get_settings()
    # The worker waits for late submits on Sunday night.
    asyncio.run(weekly_reports.maintain(settings, NOW - timedelta(minutes=1)))
    assert not calls
    asyncio.run(weekly_reports.maintain(settings, NOW))
    asyncio.run(weekly_reports.maintain(settings, NOW + timedelta(days=3)))
    assert calls == [("2025-12-29", "2026-01-05")]
    data["views"] = 19
    role = create_role(client, admin, "numbers-only", ["analytics:read"])
    _, analyst = as_user(client, admin, "viewer", role)

    async def offline(*args):
        raise analytics.AnalyticsUnavailable()

    monkeypatch.setattr(analytics, "_report", offline)
    report = client.get(WEEKLY, headers=analyst).json()
    assert report["views"] == 108 and report["archived"]
    assert not report["can_content"] and not report["can_forms"] and not report["can_translate"]
    assert not report["translations"] and not report["updates"]
    assert not ({"translations", "updates"} & {r["kind"] for r in report["recommendations"]})
    full = client.get(WEEKLY, headers=admin).json()
    assert full["translations"] and full["updates"]
    assert client.get(INSIGHTS, headers=admin).status_code == 503
    assert client.get(WEEKLY + "?weeks_ago=1", headers=admin).status_code == 503


def test_only_latest_week_can_be_archived_and_retention_can_expire_it(api, traffic):
    client, admin = api
    historical = client.get(WEEKLY + "?weeks_ago=1", headers=admin).json()
    assert historical["start"] == "2025-12-22" and not historical["archived"]
    current = client.get(WEEKLY, headers=admin).json()
    assert current["archived"] and current["generated_at"] == NOW.isoformat()

    async def stored():
        async with get_session_context() as session:
            return list(await session.scalars(select(WeeklyReport.week_start)))

    assert asyncio.run(stored()) == [weekly_reports.completed_week(NOW)]
    settings = get_settings().model_copy(update={"analytics_retention_days": 5})
    asyncio.run(weekly_reports.maintain(settings, NOW))
    assert not asyncio.run(stored())


def test_disabled_permission_and_ranges(api):
    client, admin = api
    role = create_role(client, admin, "copy", ["content:read"])
    _, headers = as_user(client, admin, "author", role)
    for path in (INSIGHTS, WEEKLY):
        assert client.get(path).status_code in (401, 403)
        assert client.get(path, headers=headers).status_code == 403
        assert client.get(path, headers=admin).json() == {"enabled": False}
    for path in [
        INSIGHTS + "?days=0",
        INSIGHTS + "?days=91",
        WEEKLY + "?weeks_ago=-1",
        WEEKLY + "?weeks_ago=12",
    ]:
        assert client.get(path, headers=admin).status_code == 422


def test_expired_weeks_do_not_leak_past_clickhouse_ttl(api, traffic, monkeypatch):
    client, admin = api
    calls, _ = traffic
    monkeypatch.setattr(get_settings(), "analytics_retention_days", 10)
    report = client.get(WEEKLY + "?weeks_ago=1", headers=admin).json()
    assert report["history"] == "expired"
    assert not report["recommendations"] and not report["gaps"] and not calls
    assert client.get(INSIGHTS + "?days=30", headers=admin).json()["history"] == "expired"
    assert not calls


def test_route_matching():
    assert insights._route("/ru/blog", {"ru"}, True) == (("page", "blog"), "ru")
    assert insights._route("/specialists", {"ru"}, True) is None
    locales = {"ru", "de"}
    for path in (
        "/",
        "/ru/about",
        "/blog",
        "/forms/contact",
        "//host",
        "/x/%00",
        "/blog/%2F",
        "/admin/users",
    ):
        assert insights._route(path, locales, False) is None
    assert insights._route("/ru/", locales, True) == (("page", "home"), "ru")
    assert insights._route("/services/house", locales, True) == (("service", "house"), "")
    assert insights._route("/de/blog/%C3%B6", locales, False) == (("post", "ö"), "de")


@needs_clickhouse
def test_real_snapshot_contains_no_attempt_ids(clickhouse, monkeypatch):  # noqa: F811
    client, headers = clickhouse
    now = datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0)
    monday = weekly_reports.completed_week(now)
    monkeypatch.setattr(endpoints, "utc_now", lambda: now)
    db = analytics._db()
    conn = analytics._connect_sync()
    try:
        stamp = datetime.combine(monday, datetime.min.time(), UTC)
        conn.insert(
            f"{db}.search_queries",
            [[stamp, "legacy\x00 query", 0, "en"]],
            column_names=["timestamp", "query", "results", "locale"],
        )
        conn.insert(
            f"{db}.form_events",
            [
                [stamp, "private", "join", 1, "open", "/about"],
                [stamp + timedelta(minutes=1), "private", "join", 1, "submit", ""],
            ],
            column_names=["timestamp", "attempt", "slug", "version", "event", "source"],
        )
        result = client.get(WEEKLY, headers=headers)
        assert result.status_code == 200, result.text
        assert result.json()["sources"] == [{"path": "/about", "opens": 1, "submits": 1}]
        assert result.json()["form_warnings"] == ["unknown_locale"]
        assert result.json()["funnel"][0]["incomplete"]
        assert result.json()["gaps"][0]["query"] == "legacy query"
        assert result.json()["archived"] and "private" not in result.text
    finally:
        conn.close()
