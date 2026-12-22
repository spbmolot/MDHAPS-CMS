"""Visitor analytics: collecting page views from the site and reports for the admin."""

import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import analytics
from app.core.datetimes import utc_now
from app.db.session import get_session
from app.security.auth import TokenData, require_permission
from app.services import insights, weekly_reports

router = APIRouter()

MAX_BODY = 4096
require_report_access = require_permission("analytics:read")


def client_ip(request: Request) -> str:
    # behind nginx uvicorn --proxy-headers has already put the visitor's address here
    return request.client.host if request.client else ""


@router.post("/collect", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def collect(request: Request) -> Response:
    """A page view sent by the site (text/plain JSON).

    Always 204: the page must not care whether analytics is on or the event was dropped.
    """
    empty = Response(status_code=status.HTTP_204_NO_CONTENT)
    if request.headers.get("dnt") == "1" or request.headers.get("sec-gpc") == "1":
        return empty
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            return empty
        body.extend(chunk)
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return empty
    if not isinstance(data, dict):
        return empty
    path = data.get("path")
    if (
        not isinstance(path, str)
        or not path.startswith("/")
        or path.startswith("//")
        or "\\" in path
        or len(path) > 512
        or "preview_token=" in path
        or "/preview/" in path
        or not path.isprintable()
    ):
        return empty
    title = data.get("title")
    referrer = data.get("referrer")
    locale = data.get("locale")
    if locale not in ("ru", "en", "de", "es", "fr", "pt", "zh", "ja", "hi", "ar"):
        locale = ""
    analytics.record_page_view(
        path=path.split("?")[0].split("#")[0],
        locale=locale,
        title=title[:300] if isinstance(title, str) and title.isprintable() else "",
        referrer=referrer[:1000] if isinstance(referrer, str) and referrer.isprintable() else None,
        site_host=request.headers.get("host"),
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent", ""),
    )
    return empty


async def _report(coro):
    try:
        return await coro
    except analytics.AnalyticsUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Analytics database unavailable"
        ) from None


@router.get("/summary")
async def summary(
    days: int = Query(7, ge=1, le=365, description="Period: the last N days, today included"),
    _: TokenData = Depends(require_report_access),
) -> dict:
    """Page views, visitors, top pages, referrers, devices and searches for the period.

    {"enabled": false} when analytics is not configured (no CLICKHOUSE_HOST).
    """
    return await _report(analytics.summary(days))


@router.get("/realtime")
async def realtime(
    minutes: int = Query(30, ge=1, le=1440),
    _: TokenData = Depends(require_report_access),
) -> dict:
    """Visitors in the last N minutes."""
    return await _report(analytics.realtime(minutes))


@router.get("/insights")
async def editorial_insights(
    days: int = Query(7, ge=1, le=90),
    user: TokenData = Depends(require_report_access),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Compare equal sets of completed UTC days, excluding today's partial traffic."""
    now = utc_now()
    start = now.date() - timedelta(days=days)
    result = await _report(
        insights.build_report(
            session, start, now.date(), now, get_settings().analytics_retention_days
        )
    )
    return insights.for_editor(result, user)


@router.get("/weekly")
async def weekly_report(
    weeks_ago: int = Query(0, ge=0, lt=weekly_reports.MAX_WEEKS),
    user: TokenData = Depends(require_report_access),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Most recent completed Monday–Sunday week (0) or an earlier one."""
    result = await _report(
        weekly_reports.weekly(
            session, utc_now(), get_settings().analytics_retention_days, weeks_ago
        )
    )
    return insights.for_editor(result, user)
