"""Pytest configuration and fixtures"""

import os
import secrets
import tempfile

# Settings are read (and cached) when app.main is imported, so the test
# environment has to be in place before that import.
#
# The database URL, the secrets and the directories are assigned, never
# setdefault: with setdefault a machine that happens to have production-like
# variables exported (or a .env real enough to matter) would make the tests
# run their drop_all/create_all and write their uploads there. Instead the
# suite always runs on a throwaway SQLite file in a temp directory — unless
# MDHAPS_TEST_DATABASE_URL is set. That variable is the explicit opt-in for
# running the whole suite against another database: the api-postgres CI job
# points it at the PostgreSQL service (the job still exports DATABASE_URL as
# well, but only for its alembic steps, which run outside pytest).
_TMP_DIR = tempfile.mkdtemp(prefix="mdhaps-tests-")
os.environ["SECRET_KEY"] = secrets.token_hex(32)
os.environ["JWT_SECRET_KEY"] = secrets.token_hex(32)
os.environ["DATABASE_URL"] = os.environ.get("MDHAPS_TEST_DATABASE_URL") or (
    f"sqlite+aiosqlite:///{_TMP_DIR}/test.db"
)
os.environ["UPLOADS_DIR"] = f"{_TMP_DIR}/uploads"
os.environ["CONFIG_DIR"] = f"{_TMP_DIR}/config"
os.environ["FLEET_DIR"] = ""  # Never provision into a developer's agency registry.
# Never contact a developer's production lead destinations from the test suite.
for _key in (
    "FORM_ADMIN_URL", "FORM_SMTP_HOST", "FORM_SMTP_USERNAME", "FORM_SMTP_PASSWORD", "FORM_EMAIL_FROM",
    "FORM_EMAIL_TO", "FORM_TELEGRAM_BOT_TOKEN", "FORM_TELEGRAM_CHAT_ID", "FORM_CRM_URL",
    "FORM_CRM_TOKEN", "FORM_CRM_FIELDS",
):
    os.environ[_key] = ""
os.environ["FORM_CRM_EVENT_VERSION"] = "v1"
os.environ["FORM_CRM_IDEMPOTENT"] = "false"
os.environ["FORM_SMTP_PORT"] = "587"
os.environ["FORM_SMTP_SECURITY"] = "starttls"

# Optional integrations are off in tests, no matter what core/api/.env (read
# because pytest runs from core/api) or the machine environment says. Nothing
# listens on 127.0.0.1:9, so even an accidental real use fails fast instead of
# talking to a dev service. Tests that need these monkeypatch the settings or
# use their own MEILISEARCH_TEST_URL / CLICKHOUSE_TEST_HOST inputs.
os.environ["REDIS_URL"] = "redis://127.0.0.1:9/15"
os.environ["MEILISEARCH_URL"] = "http://127.0.0.1:9"
os.environ["SEARCH_ENABLED"] = "true"
# No optional vector test must reuse a developer's provider or key.
os.environ["SEARCH_SEMANTIC_ENABLED"] = "false"
os.environ["SEARCH_SEMANTIC_PROVIDER"] = "ollama"
os.environ["SEARCH_SEMANTIC_OLLAMA_URL"] = "http://host.docker.internal:11434"
os.environ["SEARCH_SEMANTIC_OPENAI_BASE_URL"] = ""
os.environ["SEARCH_SEMANTIC_OPENAI_API_KEY"] = ""
os.environ["SEARCH_SEMANTIC_MODEL"] = "bge-m3"
os.environ["SEARCH_SEMANTIC_EMBEDDER"] = "default"
os.environ["CLICKHOUSE_HOST"] = ""
os.environ["THEME_REVALIDATE_URL"] = ""
os.environ["THEME_RUNTIME_URL"] = ""
os.environ["REVALIDATE_SECRET"] = ""
os.environ["PLUGIN_HOST_URL"] = ""
os.environ["PLUGIN_HOST_SECRET"] = ""
# popped rather than blanked: the setting must stay None (empty string is not
# None), and the dev .env does not set it
os.environ.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)

import asyncio  # noqa: E402
from uuid import uuid4  # noqa: E402

import fakeredis  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

import app.db.session as db_session  # noqa: E402
import app.security.auth as auth  # noqa: E402
import app.security.login_throttle as login_throttle  # noqa: E402
import app.security.rate_limit as rate_limit  # noqa: E402
import app.services.transfer_stage as transfer_stage  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.core_models import Role, User  # noqa: E402
from app.db.session import close_db, get_engine, get_session_context  # noqa: E402
from app.main import create_application  # noqa: E402


@pytest.fixture
def test_settings() -> Settings:
    """Create test settings"""
    return Settings(
        environment="development",
        debug=True,
        secret_key=os.environ["SECRET_KEY"],
        jwt_secret_key=os.environ["JWT_SECRET_KEY"],
        database_url="postgresql+asyncpg://test:test@localhost:5432/test",
        redis_url="redis://localhost:6379/1",
    )


@pytest.fixture
def app():
    """Create FastAPI test application"""
    return create_application()


@pytest.fixture
def client(app, monkeypatch):
    """Use the same isolated connections as api, even when running health tests alone."""
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    monkeypatch.setattr(db_session, "_engine", engine)
    monkeypatch.setattr(db_session, "_async_session_maker", None)
    return TestClient(app)


async def _create_admin() -> dict[str, str]:
    # Engines are bound to an event loop; drop the previous test's one
    db_session._engine = None
    db_session._async_session_maker = None
    settings = get_settings()
    engine = get_engine(settings)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with get_session_context() as session:
        role = Role(id=str(uuid4()), name="super_admin", permissions=["*"])
        user = User(
            id=str(uuid4()),
            email="admin@example.com",
            username="admin",
            password_hash="unused",
            role_id=role.id,
        )
        session.add_all([role, user])
        await session.commit()

    # The engine is bound to this event loop; TestClient runs its own.
    await close_db()

    tokens = auth.create_token_pair(user.id, user.email, "super_admin", settings)
    return {"Authorization": f"Bearer {tokens.access_token}"}


@pytest.fixture
def api(monkeypatch):
    """Client on a fresh database plus an admin's auth headers.

    The database is the throwaway SQLite file unless MDHAPS_TEST_DATABASE_URL
    opted the run into another one (the PostgreSQL CI job). The lifespan
    (Redis, Meilisearch) is not started: TestClient is used without a context
    manager. Auth, login throttling and rate limiting use an in-memory Redis.
    """
    # TestClient runs each request in a new event loop, so hand out a fresh
    # client per call; the shared FakeServer keeps the data.
    server = fakeredis.FakeServer()

    def fake_redis(*args, **kwargs):
        return fakeredis.FakeAsyncRedis(server=server, decode_responses=True)

    monkeypatch.setattr(auth, "_get_redis_client", fake_redis)
    monkeypatch.setattr(login_throttle, "get_redis", fake_redis)
    monkeypatch.setattr(rate_limit, "get_redis", fake_redis)
    monkeypatch.setattr(transfer_stage, "storage_client", fake_redis)
    headers = asyncio.run(_create_admin())

    # No connection pool: pooled asyncpg connections are bound to the event
    # loop that opened them, and TestClient uses a new loop per request.
    db_session._engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    db_session._async_session_maker = None
    return TestClient(create_application()), headers
