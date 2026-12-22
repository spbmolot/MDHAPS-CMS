"""Connection diagnostics must not include the DSN or its credentials."""

import asyncio
from unittest.mock import AsyncMock, Mock

from app.core import redis
from app.db import session


def test_startup_does_not_log_credentials(monkeypatch, test_settings):
    logs = Mock()
    engine = Mock()
    engine.dialect.name = "postgresql"
    monkeypatch.setattr(session, "_engine", None)
    monkeypatch.setattr(session, "logger", logs)
    monkeypatch.setattr(session, "create_async_engine", Mock(return_value=engine))
    monkeypatch.setattr("app.core.telemetry.instrument_engine", Mock())
    monkeypatch.setattr(redis, "logger", logs)
    monkeypatch.setattr(redis, "ConnectionPool", Mock())
    monkeypatch.setattr(redis, "Redis", Mock(return_value=AsyncMock()))
    for attr in ("_redis_client", "_redis_pubsub_client", "_connection_pool"):
        monkeypatch.setattr(redis, attr, None)
    settings = test_settings.model_copy(
        update={
            "database_url": "postgresql+asyncpg://editor:private-test-data@localhost/test",
            "redis_url": "redis://:private-test-data@localhost/1",
        }
    )
    session.get_engine(settings)
    asyncio.run(redis.init_redis(settings))
    assert logs.info.call_count == 2
    assert "private-test-data" not in str(logs.mock_calls)
    assert "://" not in str(logs.mock_calls)


def test_failure_logs_exclude_request_and_exception_data(monkeypatch, test_settings):
    import logging

    from redis.exceptions import RedisError
    from starlette.requests import Request

    from app import main

    logs = Mock()
    monkeypatch.setattr(main, "logger", logs)
    settings = test_settings.model_copy(update={"environment": "production"})
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    for name in ("httpx", "httpcore", "uvicorn.access"):
        monkeypatch.setattr(logging.getLogger(name), "level", logging.INFO)
    app = main.create_application()
    request = Request({
        "type": "http", "method": "GET", "path": "/api/search",
        "query_string": b"q=private-query&preview_token=private-token", "headers": [],
        "route": Mock(path="/api/search"),
    })
    for kind, status in ((RedisError, 503), (Exception, 500)):
        result = asyncio.run(app.exception_handlers[kind](request, kind("private-value")))
        assert result.status_code == status
    assert logs.error.call_count == 2
    assert "private-" not in str(logs.mock_calls)
    assert "/api/search" in str(logs.mock_calls)
    for name in ("httpx", "httpcore", "uvicorn.access"):
        assert not logging.getLogger(name).isEnabledFor(logging.INFO)
