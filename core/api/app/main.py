"""FastAPI application factory"""

import asyncio
import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import email_validator
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from redis.exceptions import RedisError
from sqlalchemy.exc import TimeoutError as PoolTimeout

from app import __version__
from app.api.routes import api_router
from app.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger

# Allow .local / .test domains in Pydantic EmailStr validation for development.
email_validator.SPECIAL_USE_DOMAIN_NAMES = [
    d for d in email_validator.SPECIAL_USE_DOMAIN_NAMES if d not in ("local", "test")
]

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Application lifespan context manager

    Handles startup and shutdown events for the FastAPI application.
    """
    settings: Settings = get_settings()

    # Startup
    logger.info(
        "Starting MDHAPS API",
        version=__version__,
        environment=settings.environment,
    )

    # Initialize database connection pool
    from app.db.session import init_db
    await init_db(settings)
    logger.info("Database initialized")

    # Initialize Redis connection (optional: without it the API still starts;
    # login throttling, token revocation and rate limiting are skipped and the
    # clients reconnect once Redis is reachable)
    from app.core.redis import init_redis
    try:
        await init_redis(settings)
        logger.info("Redis initialized")
    except Exception as e:
        logger.warning("Redis unavailable, starting without it", error=type(e).__name__)

    # A temporary outage still queues work. An intentional opt-out does not.
    if settings.search_enabled:
        from app.core.search import init_meilisearch
        try:
            await init_meilisearch(settings)
        except Exception as e:
            logger.warning("Meilisearch unavailable, will retry", error=type(e).__name__)
        else:
            from app.services.search_indexer import setup_content_indexes_from_database
            try:
                configured_indexes = await setup_content_indexes_from_database()
                logger.info("Per-locale search indexes configured", count=len(configured_indexes))
            except Exception as setup_error:
                logger.warning("Per-locale search index setup failed", error=type(setup_error).__name__)

    # Visitor analytics (optional: off without CLICKHOUSE_HOST; a ClickHouse that
    # is down is retried in the background)
    from app.core.analytics import init_analytics
    await init_analytics(settings)

    # Retry worker for failed webhook deliveries
    from app.services.webhook_delivery import get_webhook_delivery_service
    await get_webhook_delivery_service().start()

    # Plugin registry from the plugin host (optional: with the host down the
    # last known registry stays; the admin can sync later)
    from app.services.plugins import get_plugin_host, sync_registry
    host = get_plugin_host()
    if host is not None:
        from app.db.session import get_session_context
        try:
            async with get_session_context() as session:
                plugins = await sync_registry(session, host)
                await session.commit()
            logger.info("Plugins synced", count=len(plugins))
        except Exception as e:
            logger.warning("Plugin host unavailable at startup, registry not synced", error=str(e))

    from app.api.site_audit import stop_reports, watch_reports
    from app.services import form_delivery, weekly_reports
    from app.services.scheduling import scheduler_loop
    from app.services.sync_jobs import enabled_channels, worker
    channels = () if settings.sync_external_worker else enabled_channels()
    sync_workers = [asyncio.create_task(worker(channel)) for channel in channels]
    sync_workers.append(asyncio.create_task(watch_reports()))
    # Expire old report archives even if collection has since been disabled.
    sync_workers.append(asyncio.create_task(weekly_reports.worker(settings)))
    if form_delivery.configured_channels():
        sync_workers.append(asyncio.create_task(form_delivery.worker(settings)))
    scheduler_task = asyncio.create_task(scheduler_loop(settings.scheduler_interval_seconds))

    logger.info("MDHAPS API started successfully")

    yield

    # Shutdown
    logger.info("Shutting down MDHAPS API")

    scheduler_task.cancel()
    with suppress(asyncio.CancelledError):
        await scheduler_task

    for task in sync_workers:
        task.cancel()
    await asyncio.gather(*sync_workers, return_exceptions=True)
    await stop_reports()
    await get_webhook_delivery_service().stop()

    # Close database connections
    from app.db.session import close_db
    await close_db()
    logger.info("Database connection closed")

    # Close Redis connection
    from app.core.redis import close_redis
    await close_redis()
    logger.info("Redis connection closed")

    # Close Meilisearch
    from app.core.search import close_meilisearch
    await close_meilisearch()
    logger.info("Meilisearch closed")

    # Write the analytics events still in memory
    from app.core.analytics import close_analytics
    await close_analytics()

    from app.core.telemetry import shutdown_tracing
    shutdown_tracing()

    logger.info("MDHAPS API shut down successfully")


def create_application() -> FastAPI:
    """
    FastAPI application factory

    Creates and configures the FastAPI application instance.
    """
    settings = get_settings()

    # Configure logging
    configure_logging(settings)

    # Create FastAPI app
    app = FastAPI(
        title=settings.api_title,
        version=settings.api_version,
        description=settings.api_description,
        lifespan=lifespan,
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
    )

    @app.exception_handler(PoolTimeout)
    async def pool_timeout_handler(request: Request, exc: PoolTimeout):
        logger.warning("Database pool timeout", method=request.method)
        return JSONResponse(
            status_code=503,
            headers={"Retry-After": "1"},
            content={"detail": "Database temporarily busy"},
        )

    @app.exception_handler(RedisError)
    async def redis_error_handler(request: Request, exc: RedisError):
        logger.error(
            "Redis unavailable",
            type=type(exc).__name__,
            path=getattr(request.scope.get("route"), "path", "unmatched"),
            method=request.method,
        )
        return JSONResponse(
            status_code=503,
            content={"detail": "Service temporarily unavailable, try again later"},
        )

    @app.exception_handler(Exception)
    async def log_exception_handler(request: Request, exc: Exception):
        logger.error(
            "Unhandled exception",
            type=type(exc).__name__,
            path=getattr(request.scope.get("route"), "path", "unmatched"),
            method=request.method,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    # Add middleware
    setup_middleware(app, settings)

    # Include routers
    # Note: Using /api prefix (no version) to match frontend expectations
    app.include_router(api_router, prefix="/api")

    # Mount static files for uploads
    # Windows may not register .webp in its system MIME database.
    mimetypes.add_type("image/webp", ".webp")
    uploads_dir = settings.uploads_dir
    uploads_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")

    # Last, so the tracing middleware is the outermost one and sees every request
    from app.core.telemetry import setup_tracing
    setup_tracing(app, settings)

    return app


def setup_middleware(app: FastAPI, settings: Settings) -> None:
    """Configure application middleware"""

    # Added first, so it runs inside CORS: a 429 still carries CORS headers
    # and the admin can read it
    if settings.rate_limit_enabled:
        from app.security.rate_limit import RateLimitMiddleware

        app.add_middleware(RateLimitMiddleware, settings=settings)

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_credentials,
        allow_methods=settings.cors_methods,
        allow_headers=settings.cors_headers,
    )

    # GZip compression
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # Trusted host middleware (production only)
    if settings.is_production:
        allowed_hosts = getattr(settings, "allowed_hosts", ["*"])
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=allowed_hosts,
        )

    # Security headers middleware
    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        if (
            request.url.path.startswith("/api/auth/")
            or "draft_token" in request.query_params
            or any(
                header in request.headers
                for header in ("x-mdhaps-session", "authorization", "x-api-key")
            )
        ):
            response.headers["Cache-Control"] = "private, no-store"
        if request.url.path.startswith("/api/"):
            # Shared paths (e.g. content reads) have separate anonymous/browser representations.
            response.headers.add_vary_header("X-MDHAPS-Session")

        # User uploads (e.g. SVG) must never run scripts when opened directly
        if request.url.path.startswith("/uploads/"):
            response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"

        forwarded_proto = request.headers.get("x-forwarded-proto", request.url.scheme)
        if forwarded_proto == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response

    # Request ID middleware
    @app.middleware("http")
    async def add_request_id(request, call_next):
        import uuid

        request_id = str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id

        return response


# Create app instance
app = create_application()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()

    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
        log_level=settings.log_level.lower(),
    )
