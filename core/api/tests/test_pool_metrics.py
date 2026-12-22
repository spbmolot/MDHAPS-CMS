import asyncio

import pytest
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.health import database_pool
from app.config import get_settings
from app.db import session as db
from app.db.pool import MeasuredPool


@pytest.mark.asyncio
async def test_blocking_wait_timeout_cancellation_and_recovery():
    # Force the same async queue as PostgreSQL, even in the SQLite CI job.
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:", poolclass=MeasuredPool,
        pool_size=1, max_overflow=0, pool_timeout=0.1,
    )
    pool = engine.pool

    async def checkout():
        async with engine.connect():
            pass

    try:
        async with engine.connect():
            assert sum(pool.snapshot()["wait"]["counts"]) == 0
            with pytest.raises(PoolTimeout):
                await checkout()
            cancelled = asyncio.create_task(checkout())
            await asyncio.sleep(0)
            assert pool.snapshot()["waiting"] == 1
            cancelled.cancel()
            with pytest.raises(asyncio.CancelledError):
                await cancelled
            waiting = asyncio.create_task(checkout())
            await asyncio.sleep(0)
            assert pool.snapshot()["waiting"] == 1
        await waiting
        await checkout()
        stats = pool.snapshot()
        assert stats["waiting"] == stats["in_use"] == 0
        assert stats["peak_in_use"] == stats["timeouts"] == 1
        assert sum(stats["wait"]["counts"]) == 3
        assert sum(stats["acquire"]["counts"]) == 5
        assert stats["acquire"]["total_ms"] >= stats["wait"]["total_ms"] > 0
        assert len(stats["wait"]["counts"]) == len(stats["bounds_ms"]) + 1
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_application_uses_monitored_postgres_pool_in_one_event_loop(monkeypatch):
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "_async_session_maker", None)
    settings = get_settings().model_copy(update={"db_pool_size": 2, "db_pool_max_overflow": 0})
    engine = db.get_engine(settings)
    try:
        async with db.get_session_maker(engine)() as session:
            await session.connection()
            snapshot = (await database_pool(settings, session))["database_pool"]
            if engine.dialect.name == "postgresql":
                assert snapshot["size"] == 2
                assert snapshot["in_use"] == 0 and snapshot["peak_in_use"] == 1
                assert sum(snapshot["acquire"]["counts"]) == 1
                assert sum(snapshot["wait"]["counts"]) == 0
            else:
                assert snapshot is None
    finally:
        await db.close_db()


def test_pool_access_and_busy_response(api, monkeypatch):
    client, headers = api
    uri = "/api/health/operations/pool"
    assert client.get(uri).status_code == 401
    assert client.get(uri, headers=headers).json() == {"database_pool": None}

    def exhausted(settings):
        raise PoolTimeout("sensitive")

    monkeypatch.setattr("app.api.health.get_engine", exhausted)
    busy = client.get(uri, headers=headers)
    assert busy.status_code == 503 and busy.headers["Retry-After"] == "1"
    assert "sensitive" not in busy.text
