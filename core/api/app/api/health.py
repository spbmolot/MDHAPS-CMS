"""Health check endpoints"""

import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.config import Settings
from app.core.analytics import buffer_status
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.core.dependencies import SettingsDep
from app.core.logging import get_logger
from app.db.core_models import Content
from app.db.models.editorial import EditorialRevision
from app.db.models.webhook import WebhookDelivery
from app.db.pool import MeasuredPool
from app.db.session import get_engine, get_session
from app.security import login_throttle
from app.security.browser import check_store
from app.security.auth import require_permission
from app.services import sync_jobs

logger = get_logger(__name__)

router = APIRouter(tags=["Health"])

# Dependency probes must never turn /health into a slow or failing endpoint:
# it is the liveness signal for the platform and the data source of the admin
# dashboard. A dependency that does not answer within the timeout is simply
# reported as degraded/disconnected.
CHECK_TIMEOUT_SECONDS = 2.0


class HealthResponse(BaseModel):
    """Health check response model"""

    status: Literal["ok", "degraded", "unavailable"]
    database: Literal["healthy", "degraded"]
    redis: Literal["connected", "disconnected"]
    meilisearch: Literal["connected", "disconnected", "disabled"]
    version: str
    environment: str
    timestamp: datetime


class LivenessResponse(BaseModel):
    """Liveness probe response: the process itself, no dependencies"""

    status: Literal["ok", "degraded", "unavailable"]
    version: str
    environment: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Readiness check response with dependencies status"""

    status: Literal["ready", "not_ready"]
    version: str
    checks: dict[str, bool]
    timestamp: datetime


class PublicReadinessResponse(ReadinessResponse):
    search_enabled: bool


async def probe_database(settings: Settings) -> bool:
    """True when a trivial query succeeds quickly enough"""
    from app.db.session import get_engine

    try:
        async with asyncio.timeout(CHECK_TIMEOUT_SECONDS):
            engine = get_engine(settings)
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.warning("Health check: database probe failed", error=str(e))
        return False


async def probe_redis() -> bool:
    """True when the shared Redis client answers a ping.

    The client object stays around even when Redis was down at startup, so the
    probe reports "connected" again once Redis is back.
    """
    from app.core.redis import get_redis

    try:
        client = get_redis()
    except RuntimeError:
        return False  # never initialized
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_SECONDS):
            return bool(await client.ping())
    except Exception as e:
        logger.warning("Health check: redis probe failed", error=str(e))
        return False


async def probe_meilisearch(settings: Settings) -> bool:
    """True when Meilisearch answers its HTTP health endpoint.

    /health of Meilisearch is public (no master key needed) and this probe does
    not block the event loop, unlike the synchronous client in app.core.search.
    """
    if not settings.search_enabled:
        return False
    url = f"{settings.meilisearch_url.rstrip('/')}/health"
    try:
        # HTTPX timeouts are per I/O operation. Bound the whole probe as well,
        # including client setup and a server that sends data very slowly.
        async with asyncio.timeout(CHECK_TIMEOUT_SECONDS):
            async with httpx.AsyncClient(timeout=CHECK_TIMEOUT_SECONDS) as client:
                response = await client.get(url)
                return response.status_code == 200
    except Exception as e:
        logger.warning("Health check: meilisearch probe failed", error=str(e))
        return False


async def check_dependencies(settings: Settings) -> tuple[bool, bool, bool]:
    """(database, redis, meilisearch) probed concurrently, never raising"""
    database_ok, redis_ok, meilisearch_ok = await asyncio.gather(
        probe_database(settings),
        probe_redis(),
        probe_meilisearch(settings),
    )
    return database_ok, redis_ok, meilisearch_ok


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: SettingsDep) -> HealthResponse:
    """
    Service health with dependency status.

    Always answers 200, even when dependencies are down: this endpoint is the
    liveness signal, and a missing Redis or Meilisearch must not restart or
    hide an otherwise working API (both have documented fallbacks). The
    dependency states are reported in the database/redis/meilisearch fields
    instead; the probes are capped at CHECK_TIMEOUT_SECONDS each.

    `status` is "degraded" only when the database is degraded: it is the one
    dependency the API cannot work without.
    """
    database_ok, redis_ok, meilisearch_ok = await check_dependencies(settings)

    return HealthResponse(
        status="ok" if database_ok else "degraded",
        database="healthy" if database_ok else "degraded",
        redis="connected" if redis_ok else "disconnected",
        meilisearch=("connected" if meilisearch_ok else "disconnected") if settings.search_enabled else "disabled",
        version=__version__,
        environment=settings.environment,
        timestamp=utc_now(),
    )


@router.get("/health/live", response_model=LivenessResponse)
async def liveness_check(settings: SettingsDep) -> LivenessResponse:
    """
    Kubernetes liveness probe endpoint

    Returns 200 if the application is running.
    Failure indicates the container should be restarted.
    """
    return LivenessResponse(
        status="ok",
        version=__version__,
        environment=settings.environment,
        timestamp=utc_now(),
    )


@router.get("/health/ready", response_model=PublicReadinessResponse)
async def readiness_check(settings: SettingsDep, response: Response) -> PublicReadinessResponse:
    """
    Kubernetes readiness probe endpoint

    Returns 200 if the application is ready to serve traffic, 503 otherwise.
    Ready means the database answers: Redis and Meilisearch have documented
    fallbacks, so their state is reported in the checks but does not affect
    readiness.
    """
    database_ok, redis_ok, meilisearch_ok = await check_dependencies(settings)

    checks = {
        "api": True,
        "database": database_ok,
        "redis": redis_ok,
        "meilisearch": meilisearch_ok,
    }

    ready = database_ok
    if not ready:
        response.status_code = 503

    return PublicReadinessResponse(
        status="ready" if ready else "not_ready",
        search_enabled=settings.search_enabled,
        version=__version__,
        checks=checks,
        timestamp=utc_now(),
    )


async def probe_sessions(settings: Settings) -> bool:
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_SECONDS):
            await check_store(settings)
            await login_throttle.get_redis().ping()
            return True
    except Exception as exc:
        logger.warning("Health check: session probe failed", error=type(exc).__name__)
        return False


@router.get("/health/editorial", response_model=ReadinessResponse)
async def editorial_readiness(settings: SettingsDep, response: Response) -> ReadinessResponse:
    """Separate from the public endpoint so a session outage never drains public readers."""
    database, sessions = await asyncio.gather(probe_database(settings), probe_sessions(settings))
    ready = database and sessions
    response.headers["Cache-Control"] = "no-store"
    if not ready:
        response.status_code = 503
    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        version=__version__,
        checks={"database": database, "sessions": sessions},
        timestamp=utc_now(),
    )


def _last_backup(config_dir: Path) -> datetime | None:
    try:
        marker = json.loads((config_dir / ".last-backup.json").read_text(encoding="utf-8"))
        return normalize_datetime_to_utc(datetime.fromisoformat(marker["completed_at"]))
    except (OSError, ValueError, TypeError, KeyError):
        return None


_operations = [Depends(require_permission("settings:manage"))]


@router.get("/health/operations/pool", dependencies=[Depends(require_permission("operations:read"))])
async def database_pool(settings: SettingsDep, session: AsyncSession = Depends(get_session)) -> dict:
    """Sample only this API process, without probing any external service."""
    await session.commit()
    pool = get_engine(settings).pool
    return {"database_pool": pool.snapshot() if isinstance(pool, MeasuredPool) else None}


@router.get("/health/operations", dependencies=[Depends(require_permission("operations:read"))])
async def operations(settings: SettingsDep, session: AsyncSession = Depends(get_session)) -> dict:
    """Read-only operations scope. Retry and reindex still require settings management."""
    jobs = await sync_jobs.status(session)
    counts = dict((await session.execute(
        select(WebhookDelivery.status, func.count())
        .where(WebhookDelivery.status.in_(("pending", "retrying", "failed")))
        .group_by(WebhookDelivery.status)
    )).all())
    now = utc_now()
    recent_failures = await session.scalar(select(func.count()).select_from(WebhookDelivery).where(
        WebhookDelivery.status == "failed",
        WebhookDelivery.completed_at >= now - timedelta(hours=1),
    ))
    oldest = []
    scheduled = await session.scalar(select(func.min(EditorialRevision.publish_at)).where(
        EditorialRevision.state == "scheduled", EditorialRevision.publish_at <= now))
    if scheduled is not None:
        oldest.append(normalize_datetime_to_utc(scheduled))
    for state, due in (("draft", Content.publish_at), ("published", Content.unpublish_at)):
        timestamp = await session.scalar(select(func.min(due)).where(Content.status == state, due <= now))
        if timestamp is not None:
            oldest.append(normalize_datetime_to_utc(timestamp))
    # All reads are complete. Do not retain a connection during external probes.
    await session.commit()
    pool = get_engine(settings).pool
    redis, meili, backup = await asyncio.gather(
        probe_redis(), probe_meilisearch(settings), asyncio.to_thread(_last_backup, settings.config_dir)
    )
    return {
        "redis": redis,
        "meilisearch": meili,
        "search_enabled": settings.search_enabled,
        "last_backup_at": backup,
        "analytics_process": buffer_status(),
        "database_pool": pool.snapshot() if isinstance(pool, MeasuredPool) else None,
        "jobs": jobs,
        "webhooks": {key: counts.get(key, 0) for key in ("pending", "retrying", "failed")},
        "webhook_failures_1h": recent_failures,
        "scheduler_lag_seconds": int((now - min(oldest)).total_seconds()) if oldest else 0,
    }


@router.post("/health/operations/retry", dependencies=_operations)
async def retry_operations(session: AsyncSession = Depends(get_session)) -> dict:
    return {"scheduled": await sync_jobs.retry_failed(session)}


@router.post("/health/operations/reindex", dependencies=_operations, status_code=202)
async def schedule_reindex(session: AsyncSession = Depends(get_session)) -> dict:
    if not sync_jobs.enqueue(session, "search", action="locales"):
        raise HTTPException(503, "Search is disabled")
    return {"queued": True}
