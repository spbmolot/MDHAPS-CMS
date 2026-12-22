"""Database session management with SQLAlchemy 2.0 async"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import Settings
from app.db.pool import MeasuredPool
from app.core.logging import get_logger

logger = get_logger(__name__)

# Global engine and session maker
_engine: AsyncEngine | None = None
_async_session_maker: async_sessionmaker[AsyncSession] | None = None


def get_engine(settings: Settings) -> AsyncEngine:
    """Get or create async database engine"""
    global _engine

    if _engine is None:
        engine_kwargs: dict = {
            "echo": settings.debug,
            # SQL bind parameters can contain private form answers and uploaded file data.
            "hide_parameters": True,
            "pool_pre_ping": True,
        }
        if not settings.database_url.startswith("sqlite"):
            engine_kwargs.update(
                poolclass=MeasuredPool,
                pool_size=settings.db_pool_size,
                max_overflow=settings.db_pool_max_overflow,
                pool_timeout=settings.db_pool_timeout_seconds,
            )
        _engine = create_async_engine(
            settings.database_url,
            **engine_kwargs,
        )
        from app.core.telemetry import instrument_engine
        instrument_engine(_engine)
        logger.info("Database engine created", dialect=_engine.dialect.name)

    return _engine


def get_session_maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Get or create async session maker"""
    global _async_session_maker

    if _async_session_maker is None:
        _async_session_maker = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
        logger.info("Session maker created")

    return _async_session_maker


async def init_db(settings: Settings) -> None:
    """Initialize database connection"""
    engine = get_engine(settings)
    get_session_maker(engine)
    logger.info("Database initialized")


async def close_db() -> None:
    """Close database connection"""
    global _engine, _async_session_maker

    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _async_session_maker = None
        logger.info("Database connection closed")


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency for getting database session.

    Commits the transaction once the endpoint finishes without an error and
    rolls it back otherwise, so endpoints only need to flush().

    Usage in FastAPI:
        @app.get("/users")
        async def get_users(session: AsyncSession = Depends(get_session)):
            ...
    """
    from app.config import get_settings

    settings = get_settings()
    engine = get_engine(settings)
    session_maker = get_session_maker(engine)

    async with session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_session_context() -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager for database session (for use outside of FastAPI)

    Usage:
        async with get_session_context() as session:
            result = await session.execute(query)
    """
    from app.config import get_settings

    settings = get_settings()
    engine = get_engine(settings)
    session_maker = get_session_maker(engine)

    async with session_maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
