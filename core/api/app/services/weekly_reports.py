"""Automatic reports for completed UTC calendar weeks, shared across API workers."""

import asyncio
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core import analytics
from app.core.datetimes import utc_now
from app.core.logging import get_logger
from app.db.models.weekly_report import WeeklyReport
from app.db.session import get_session_context
from app.services.insights import build_report

logger = get_logger(__name__)
MAX_WEEKS = 12


def completed_week(now: datetime, weeks_ago: int = 0) -> date:
    return now.date() - timedelta(days=now.weekday(), weeks=1 + weeks_ago)


def _keep_from(now: datetime, retention: int) -> date:
    # A snapshot can include search phrases from its first day. Expire it with those events.
    return max(completed_week(now, MAX_WEEKS - 1), now.date() - timedelta(days=retention - 1))


async def weekly(
    session: AsyncSession,
    now: datetime,
    retention: int,
    weeks_ago: int = 0,
    *,
    automatic: bool = False,
) -> dict | None:
    if not analytics.analytics_enabled():
        return {"enabled": False}
    week = completed_week(now, weeks_ago)
    eligible = week >= _keep_from(now, retention)
    if eligible:
        saved = await session.get(WeeklyReport, week)
        if saved:
            return saved.report
    # Wait for Sunday-night attempts to finish. Never backdate an editorial
    # snapshot of an older week using the current state of the catalogue.
    archive = eligible and weeks_ago == 0 and (now.weekday() != 0 or now.hour >= 1)
    if automatic and not archive:
        return None
    report = await build_report(session, week, week + timedelta(weeks=1), now, retention)
    if not archive or not report["enabled"]:
        return report
    # Multiple processes can start at once. All readers see the winning snapshot.
    insert = sqlite_insert if session.get_bind().dialect.name == "sqlite" else pg_insert
    await session.execute(
        insert(WeeklyReport)
        .values(week_start=week, report={**report, "archived": True})
        .on_conflict_do_nothing(index_elements=["week_start"])
    )
    return await session.scalar(select(WeeklyReport.report).where(WeeklyReport.week_start == week))


async def maintain(settings: Settings, now: datetime) -> None:
    async with get_session_context() as session:
        await session.execute(
            delete(WeeklyReport).where(
                WeeklyReport.week_start < _keep_from(now, settings.analytics_retention_days)
            )
        )
        await session.commit()
        if not analytics.analytics_enabled():
            return
        await weekly(session, now, settings.analytics_retention_days, automatic=True)
        await session.commit()


async def worker(settings: Settings) -> None:
    """Catch up on startup, retry on failures, never delay serving the site."""
    while True:
        try:
            await maintain(settings, utc_now())
        except Exception as exc:  # retry a transient ClickHouse or SQL outage
            logger.warning("Weekly report postponed", error=type(exc).__name__)
        await asyncio.sleep(300 if settings.clickhouse_host else 86400)
