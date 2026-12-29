"""Tests for health check endpoints"""

import asyncio
import time

import fakeredis
from fastapi.testclient import TestClient

import app.api.health as health
import app.core.redis as core_redis
import app.db.session as session_module
from app import __version__
from app.config import get_settings


def patch_probes(monkeypatch, database=None, redis=None, meilisearch=None):
    """Replace dependency probes with stubs (they are awaited, so they must be async)"""
    if database is not None:
        async def probe_database(settings):
            return database
        monkeypatch.setattr(health, "probe_database", probe_database)
    if redis is not None:
        async def probe_redis():
            return redis
        monkeypatch.setattr(health, "probe_redis", probe_redis)
    if meilisearch is not None:
        async def probe_meilisearch(settings):
            return meilisearch
        monkeypatch.setattr(health, "probe_meilisearch", probe_meilisearch)


def test_health_check(client: TestClient):
    """Basic health check answers the documented contract"""
    response = client.get("/api/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["ok", "degraded", "unavailable"]
    assert data["database"] in ["healthy", "degraded"]
    assert data["redis"] in ["connected", "disconnected"]
    assert data["meilisearch"] in ["connected", "disconnected"]
    assert "version" in data
    assert "environment" in data
    assert "timestamp" in data


def test_health_check_reports_sqlite_as_healthy(client: TestClient):
    """In the test setup (SQLite in a temp file) the database probe is healthy"""
    data = client.get("/api/health").json()
    assert data["database"] == "healthy"
    assert data["status"] == "ok"


def test_liveness_check(client: TestClient):
    """Test Kubernetes liveness probe endpoint"""
    response = client.get("/api/health/live")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == __version__


def test_readiness_check(client: TestClient):
    """Test Kubernetes readiness probe endpoint"""
    response = client.get("/api/health/ready")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["ready", "not_ready"]
    assert "checks" in data
    assert isinstance(data["checks"], dict)
    assert "api" in data["checks"]
    assert data["checks"]["database"] is True


# --- dependency states in the response ------------------------------------------


def test_health_reports_redis_connected(client: TestClient, monkeypatch):
    server = fakeredis.FakeServer()
    monkeypatch.setattr(
        core_redis, "_redis_client",
        fakeredis.FakeAsyncRedis(server=server, decode_responses=True),
    )

    data = client.get("/api/health").json()
    assert data["redis"] == "connected"


def test_health_reports_redis_disconnected_when_never_initialized(client: TestClient, monkeypatch):
    monkeypatch.setattr(core_redis, "_redis_client", None)

    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["redis"] == "disconnected"


def test_health_survives_a_dead_redis(client: TestClient, monkeypatch):
    """A Redis that accepts no commands must not fail or hang the health check"""
    server = fakeredis.FakeServer()
    server.connected = False
    monkeypatch.setattr(
        core_redis, "_redis_client",
        fakeredis.FakeAsyncRedis(server=server, decode_responses=True),
    )

    started = time.monotonic()
    response = client.get("/api/health")
    elapsed = time.monotonic() - started

    assert response.status_code == 200
    assert response.json()["redis"] == "disconnected"
    # generous ceiling for a loaded CI machine
    assert elapsed < health.CHECK_TIMEOUT_SECONDS + 3


def test_health_reports_database_degraded(client: TestClient, monkeypatch):
    """A failing database degrades the database field and the overall status, still 200"""
    patch_probes(monkeypatch, database=False)

    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["database"] == "degraded"
    assert data["status"] == "degraded"


def test_health_reports_dependencies_disconnected(client: TestClient, monkeypatch):
    """Dependency states map onto the documented response fields"""
    patch_probes(monkeypatch, database=True, redis=False, meilisearch=False)

    data = client.get("/api/health").json()
    assert data["database"] == "healthy"
    assert data["redis"] == "disconnected"
    assert data["meilisearch"] == "disconnected"
    # Redis and Meilisearch are optional by design: the API keeps serving
    assert data["status"] == "ok"


def test_health_reports_meilisearch_connected(client: TestClient, monkeypatch):
    patch_probes(monkeypatch, meilisearch=True)

    data = client.get("/api/health").json()
    assert data["meilisearch"] == "connected"


def test_readiness_is_503_when_database_is_degraded(client: TestClient, monkeypatch):
    patch_probes(monkeypatch, database=False)

    response = client.get("/api/health/ready")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "not_ready"
    assert data["checks"]["database"] is False


# --- the probes themselves -------------------------------------------------------


async def test_probe_database_false_for_a_broken_url(monkeypatch):
    """SQLite in a directory that does not exist fails fast instead of hanging"""
    from sqlalchemy.ext.asyncio import create_async_engine

    monkeypatch.setattr(
        session_module, "_engine",
        create_async_engine("sqlite+aiosqlite:////no-such-dir-anywhere/db.sqlite"),
    )
    assert await health.probe_database(get_settings()) is False


async def test_probe_database_true_for_sqlite():
    assert await health.probe_database(get_settings()) is True


async def test_probe_redis_without_initialization(monkeypatch):
    monkeypatch.setattr(core_redis, "_redis_client", None)
    assert await health.probe_redis() is False


async def test_probe_redis_with_fake_server(monkeypatch):
    server = fakeredis.FakeServer()
    monkeypatch.setattr(
        core_redis, "_redis_client",
        fakeredis.FakeAsyncRedis(server=server, decode_responses=True),
    )
    assert await health.probe_redis() is True
    server.connected = False
    assert await health.probe_redis() is False


async def test_probe_meilisearch_unreachable_is_fast_and_false(monkeypatch):
    """Nothing listens on 127.0.0.1:1, the refusal is immediate"""
    monkeypatch.setattr(get_settings(), "meilisearch_url", "http://127.0.0.1:1")

    started = time.monotonic()
    assert await health.probe_meilisearch(get_settings()) is False
    assert time.monotonic() - started < health.CHECK_TIMEOUT_SECONDS + 1


async def test_meilisearch_probe_has_one_deadline(monkeypatch):
    """A responding but stalled server must not hold up the health endpoint."""
    cancelled = asyncio.Event()

    async def stalled(self, url):
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            cancelled.set()
            raise

    monkeypatch.setattr(get_settings(), "meilisearch_url", "http://localhost:7700")
    monkeypatch.setattr(health, "CHECK_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(health.httpx.AsyncClient, "get", stalled)
    assert await asyncio.wait_for(health.probe_meilisearch(get_settings()), timeout=5) is False
    assert cancelled.is_set()
