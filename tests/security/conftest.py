"""Fixtures for the security tests: a fully isolated application per test.

Every test gets:
- a fresh SQLite schema in the temp file prepared by tests/conftest.py
  (never the working database, never PostgreSQL);
- freshly seeded roles and users with fixed ids and known passwords;
- an in-memory Redis (fakeredis) for login throttling, token revocation
  and rate limiting, so counters never leak between tests;
- a TestClient without the lifespan, so nothing talks to real services.
"""

import asyncio

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

import app.db.session as db_session
import app.security.auth as auth
import app.security.login_throttle as login_throttle
import app.security.rate_limit as rate_limit
from app.config import get_settings
from app.db.base import Base
from app.db.core_models import Role, User
from app.db.session import close_db, get_engine, get_session_context
from app.main import create_application
from app.security.permissions import SYSTEM_ROLES

from seed_consts import (
    CONTRIBUTOR_EMAIL,
    CONTRIBUTOR_PASSWORD,
    EDITOR_EMAIL,
    EDITOR_PASSWORD,
    ROLE_ADMIN,
    ROLE_CONTRIBUTOR,
    ROLE_EDITOR,
    ROLE_SUPER_ADMIN,
    ROOT_EMAIL,
    ROOT_PASSWORD,
    USER_CONTRIBUTOR,
    USER_EDITOR,
    USER_ROOT,
)

# bcrypt is deliberately slow; hashing once per session keeps the suite fast.
# The hash is a self-contained string, reusing it across reseeds is fine.
_PASSWORD_HASHES: dict[str, str] = {}


def _hash_once(password: str) -> str:
    if password not in _PASSWORD_HASHES:
        _PASSWORD_HASHES[password] = auth.hash_password(password)
    return _PASSWORD_HASHES[password]


def _seed_rows() -> list:
    roles = [
        Role(id=ROLE_SUPER_ADMIN, name="super_admin", permissions=SYSTEM_ROLES["super_admin"]),
        Role(id=ROLE_ADMIN, name="admin", permissions=SYSTEM_ROLES["admin"]),
        Role(id=ROLE_EDITOR, name="editor", permissions=SYSTEM_ROLES["editor"]),
        Role(id=ROLE_CONTRIBUTOR, name="contributor", permissions=SYSTEM_ROLES["contributor"]),
    ]
    users = [
        User(
            id=USER_ROOT, email=ROOT_EMAIL, username="sectestroot",
            password_hash=_hash_once(ROOT_PASSWORD), role_id=ROLE_SUPER_ADMIN,
            is_active=True, email_verified=True,
        ),
        User(
            id=USER_EDITOR, email=EDITOR_EMAIL, username="sectesteditor",
            password_hash=_hash_once(EDITOR_PASSWORD), role_id=ROLE_EDITOR,
            is_active=True, email_verified=True,
        ),
        User(
            id=USER_CONTRIBUTOR, email=CONTRIBUTOR_EMAIL, username="sectestcontrib",
            password_hash=_hash_once(CONTRIBUTOR_PASSWORD), role_id=ROLE_CONTRIBUTOR,
            is_active=True, email_verified=True,
        ),
    ]
    return roles + users


async def _reset_database() -> None:
    # Engines are bound to an event loop; drop the previous test's one
    db_session._engine = None
    db_session._async_session_maker = None
    settings = get_settings()
    engine = get_engine(settings)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with get_session_context() as session:
        session.add_all(_seed_rows())
        await session.commit()

    # The engine is bound to this event loop; TestClient runs its own
    await close_db()


@pytest.fixture
def client(monkeypatch):
    """TestClient on a fresh database with in-memory Redis, no lifespan"""
    server = fakeredis.FakeServer()

    def fake_redis(*args, **kwargs):
        return fakeredis.FakeAsyncRedis(server=server, decode_responses=True)

    monkeypatch.setattr(auth, "_get_redis_client", fake_redis)
    monkeypatch.setattr(login_throttle, "get_redis", fake_redis)
    monkeypatch.setattr(rate_limit, "get_redis", fake_redis)

    asyncio.run(_reset_database())

    # No connection pool: pooled connections are bound to the event loop that
    # opened them, and the seeding above ran in a different one
    db_session._engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    db_session._async_session_maker = None
    return TestClient(create_application())


def _bearer(user_id: str, email: str, role: str) -> dict[str, str]:
    tokens = auth.create_token_pair(user_id, email, role, get_settings())
    return {"Authorization": f"Bearer {tokens.access_token}"}


@pytest.fixture
def root_headers(client) -> dict[str, str]:
    """Authorization headers of the seeded super_admin"""
    return _bearer(USER_ROOT, ROOT_EMAIL, "super_admin")


@pytest.fixture
def editor_headers(client) -> dict[str, str]:
    """Authorization headers of the seeded editor"""
    return _bearer(USER_EDITOR, EDITOR_EMAIL, "editor")


@pytest.fixture
def contributor_headers(client) -> dict[str, str]:
    """Authorization headers of the seeded contributor (a regular user)"""
    return _bearer(USER_CONTRIBUTOR, CONTRIBUTOR_EMAIL, "contributor")


# Backwards-compatible fixture names used by some of the original tests
@pytest.fixture
def auth_headers(contributor_headers) -> dict[str, str]:
    """A regular authenticated user (kept under the original fixture name)"""
    return contributor_headers


@pytest.fixture
def admin_headers(root_headers) -> dict[str, str]:
    """The super_admin (kept under the original fixture name)"""
    return root_headers


def pytest_configure(config):
    """Register custom markers"""
    config.addinivalue_line("markers", "security: mark test as security test")
    config.addinivalue_line("markers", "owasp: mark test as OWASP Top 10 test")
    config.addinivalue_line("markers", "asvs: mark test as ASVS compliance test")
    config.addinivalue_line("markers", "critical: mark test as critical security test")
