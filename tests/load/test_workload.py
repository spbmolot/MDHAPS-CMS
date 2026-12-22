"""Tests of the generator including a run against an isolated in-process API."""

import asyncio
import json
import random
from collections import Counter
from datetime import UTC, datetime, timedelta
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import AsyncMock

import fakeredis
import httpx
import pytest
from pydantic import ValidationError

import burst
import workload as w

API = "http://127.0.0.1:49001"
SITE = "http://127.0.0.1:49002"


@pytest.mark.parametrize(
    "invalid",
    [
        {"routes": {"external": 1}},
        {"media_kib": {"0": 1}},
        {"concurrency": 0},
        {"editors": -1},
        {"articles": []},
        {"locales": {"fr": 1}},
        {"queries": {"en": {"q": 2}}},
        {"phases": [{"name": "seed", "rps": 5, "seconds": 10}]},
        {"phases": [{"name": "peak", "rps": 0, "seconds": 10}]},
        {"phases": [{"name": "peak", "rps": 1, "seconds": 1}] * 2},
    ],
)
def test_profile_rejects_unsupported_or_ambiguous_input(invalid):
    with pytest.raises(ValidationError):
        w.load_profile(invalid)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com:49001",
        "http://127.0.0.1:49001@remote",
        API + "/api",
        API + "?x",
        "http://127.0.0.1:80",
    ],
)
def test_reject_nonlocal_origins_before_any_setup(url):
    with pytest.raises(ValueError):
        asyncio.run(w.run_workload(api=API, site=url, email="", password=""))


def test_nearest_rank_and_aggregate_over_requests():
    stats = w.Metrics(Counter({5: 50, 10: 44}))
    stats.merge(w.Metrics(Counter({25: 4, 85: 1, 999: 1}), Counter({"503": 1}), 3))
    assert stats.report() == {
        "requests": 100,
        "missed": 3,
        "errors": 1,
        "error_types": {"503": 1},
        "p50_ms": 5,
        "p95_ms": 25,
        "p99_ms": 85,
    }
    assert w.Metrics().report()["p99_ms"] is None


def test_overload_and_invalid_responses_are_counted():
    async def slow(request):
        await asyncio.sleep(0.25)
        return httpx.Response(503)

    async def run():
        profile = w.load_profile({"routes": {"content": 1}, "concurrency": 1})
        async with httpx.AsyncClient(
            base_url=API, transport=httpx.MockTransport(slow)
        ) as client:
            readers = w.Readers(client, SITE, profile, {}, {}, random.Random(1))
            result = await w.run_phase(
                w.Phase(name="test", rps=20, seconds=1), readers, []
            )
            assert not result["ok"]
            stats = result["readers"]
            assert stats["missed"] > 0 and stats["requests"] > 0
            assert stats["requests"] + stats["missed"] == 20
            assert stats["errors"] == stats["error_types"]["503"] == stats["requests"]
            assert (
                sum(group["missed"] for group in result["groups"].values())
                == stats["missed"]
            )

        async def malformed():
            raise KeyError("sensitive")

        metrics = w.Metrics()
        await w.measure(metrics, perf_counter(), malformed, 1)
        await w.measure(metrics, perf_counter(), lambda: asyncio.sleep(1), 0.01)
        assert metrics.report()["error_types"] == {
            "invalid_response": 1,
            "TimeoutError": 1,
        }

    asyncio.run(run())


@pytest.fixture
def api(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.db import session as db
    from app.db.base import Base
    from app.db.init_db import create_admin_user, create_default_roles
    from app.db.models.translation import Locale
    from app.main import create_application
    from app.security import auth, login_throttle, rate_limit
    from app.services import sync_jobs

    settings = get_settings()
    monkeypatch.setattr(
        settings, "database_url", f"sqlite+aiosqlite:///{tmp_path}/load.db"
    )
    monkeypatch.setattr(settings, "uploads_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "admin_origins", [API])
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "_async_session_maker", None)

    server = fakeredis.FakeServer()

    def fake_redis(*args, **kwargs):
        return fakeredis.FakeAsyncRedis(server=server, decode_responses=True)

    monkeypatch.setattr(auth, "_get_redis_client", fake_redis)
    monkeypatch.setattr(login_throttle, "get_redis", fake_redis)
    monkeypatch.setattr(rate_limit, "get_redis", fake_redis)
    monkeypatch.setattr(sync_jobs, "deliver", AsyncMock())
    app = create_application()
    email, password = "load-admin@example.com", "local-test-only"

    async def isolated(test):
        try:
            async with db.get_engine(settings).begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            async with db.get_session_context() as session:
                roles = await create_default_roles(session)
                session.add(
                    Locale(
                        code="en",
                        name="English",
                        native_name="English",
                        is_default=True,
                    )
                )
                await create_admin_user(session, email, password, roles["super_admin"])
            await test(email, password)
        finally:
            await db.close_db()

    return app, isolated


def test_isolated_browser_editors_and_public_requests(api, monkeypatch):
    app, isolated = api
    sessions, events = set(), []

    async def check_channels(request):
        if request.url.path.startswith("/api/editorial/"):
            sessions.add(request.headers["cookie"])
            assert request.headers["origin"] == API
        if request.method == "GET" and request.url.path == "/api/content/post":
            assert (
                "cookie" not in request.headers
                and "authorization" not in request.headers
            )

    def test_client(origin, profile, **kwargs):
        return httpx.AsyncClient(
            base_url=origin,
            transport=httpx.ASGITransport(app=app),
            event_hooks={"request": [check_channels]},
            **kwargs,
        )

    monkeypatch.setattr(w, "client", test_client)
    profile = {
        "editors": 2,
        "articles": [1],
        "media_kib": {"16": 1},
        "routes": {"content": 1},
        "phases": [{"name": "test", "rps": 2, "seconds": 1}],
    }

    async def run(email, password):
        result = await w.run_workload(
            api=API,
            site=SITE,
            email=email,
            password=password,
            profile=profile,
            on_phase=lambda *args: events.append(args),
        )
        assert result["ok"], result
        assert len(sessions) == len(result["seed"]["drafts"]) == 2
        assert result["phases"][0]["groups"]["editor.save"]["requests"] == 2
        assert events == [
            ("seed", True),
            ("seed", False),
            ("test", True),
            ("test", False),
        ]
        assert all(
            value not in json.dumps(result) for value in [email, password, *sessions]
        )

    asyncio.run(isolated(run))


def test_burst_revision_approval_and_expiry(api, monkeypatch):
    from app.services.scheduling import process_due_content

    app, isolated = api
    calls = []

    async def run(email, password):
        async with (
            httpx.AsyncClient(
                base_url=API, transport=httpx.ASGITransport(app=app)
            ) as admin,
            httpx.AsyncClient(
                base_url=API, transport=httpx.ASGITransport(app=app)
            ) as public,
        ):
            token = await w.post(
                admin, "/api/auth/login", json={"email": email, "password": password}
            )
            admin.headers["Authorization"] = "Bearer " + token["access_token"]
            lab = SimpleNamespace(
                public=public, admin=admin, delay=0, drain=AsyncMock()
            )

            async def check(lab, slugs, expected):
                calls.append(expected)
                assert await burst.visible(lab, "api", slugs[0]) == expected

            async def observe(lab, slugs, expected, due):
                assert lab.delay == burst.DELAY_SECONDS
                assert await process_due_content(due - timedelta(seconds=1)) == 0
                assert await process_due_content(due + timedelta(seconds=1)) == 1
                await check(lab, slugs, expected)
                return {"ok": True}

            monkeypatch.setattr(burst, "observe", observe)
            monkeypatch.setattr(burst, "check", check)
            result = await burst.run_burst(lab, count=1)
            assert result["ok"] and lab.delay == 0
            assert calls == [False, True, True, False]
            assert lab.drain.await_count == 2

    asyncio.run(isolated(run))


@pytest.mark.parametrize("expected", [True, False])
def test_first_public_observation_and_second_check_after_drain(expected):
    slugs = [f"series{i // 50}-{i}" for i in range(101)]
    calls = Counter()

    async def respond(request):
        path = request.url.path
        calls[path] += 1
        assert "authorization" not in request.headers
        if path == "/api/search":
            marker = request.url.params["q"]
            hits = [
                {"slug": s, "title": burst.title(s)}
                for s in slugs
                if s.startswith(marker + "-")
            ]
            return httpx.Response(200, json={"hits": hits if expected else []})
        name = burst.title(path.split("/")[-1])
        if not expected:
            return httpx.Response(404)
        if path.startswith("/blog/"):
            return httpx.Response(200, text=f"<h1>{name}</h1>")
        return httpx.Response(
            200, json={"fields": {"title": name}, "status": "published"}
        )

    async def run():
        async with httpx.AsyncClient(
            base_url=API, transport=httpx.MockTransport(respond)
        ) as public:
            lab = SimpleNamespace(public=public, site=SITE, drain=AsyncMock())
            due = datetime.now(UTC) + timedelta(milliseconds=40)
            result = await burst.observe(lab, slugs, expected, due)
            assert result["ok"] and calls["/api/search"] == 6
            assert all(calls["/blog/" + slug] == 2 for slug in slugs)
            assert all(calls["/api/content/post/" + slug] == 2 for slug in slugs)
            for channel in burst.CHANNELS:
                assert result[channel]["observed"] == 101
                assert result[channel]["p99_ms"] <= result[channel]["max_ms"]
                assert all(result["first_observed_ms"][s][channel] >= 0 for s in slugs)
            lab.drain.assert_awaited_once()

    asyncio.run(run())
