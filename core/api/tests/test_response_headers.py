"""The HTTP header layer must preserve the ASGI stream and the cache boundary."""

from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from starlette.responses import JSONResponse

from app.config import get_settings
from app.main import setup_middleware
from app.security.response_headers import ResponseHeadersMiddleware


@pytest.fixture
async def site():
    app = FastAPI()
    settings = get_settings().model_copy(update={"cors_origins": ["http://admin.test"]})
    setup_middleware(app, settings)

    @app.get("/{path:path}")
    async def demo(path: str):
        return JSONResponse(
            {"value": "x" * 2048},
            headers={"Cache-Control": "public, max-age=90", "Vary": "Accept-Language"},
        )

    async with httpx.AsyncClient(
        base_url="http://test", transport=httpx.ASGITransport(app=app)
    ) as client:
        yield client


async def test_response_identifiers_and_cache_keys_survive_compression_and_cors(site):
    first = await site.get(
        "/api/content/post",
        headers={"Origin": "http://admin.test", "Accept-Encoding": "gzip", "X-Request-ID": "sent"},
    )
    second = await site.get("/api/content/post")
    assert first.json()["value"] == "x" * 2048
    assert first.headers["content-encoding"] == "gzip"
    assert first.headers["cache-control"] == "public, max-age=90"
    assert first.headers["access-control-allow-origin"] == "http://admin.test"
    assert {v.strip().lower() for v in first.headers["vary"].split(",")} >= {
        "accept-language", "accept-encoding", "origin", "x-mdhaps-session",
    }
    assert UUID(first.headers["x-request-id"]).version == 4
    assert first.headers["x-request-id"] != second.headers["x-request-id"]
    assert first.headers["x-content-type-options"] == "nosniff"
    assert first.headers["x-frame-options"] == "DENY"
    assert first.headers["x-xss-protection"] == "1; mode=block"
    assert "strict-transport-security" not in first.headers


@pytest.mark.parametrize(("path", "headers"), [
    ("/api/auth/me", {}),
    ("/api/content/page?draft_token=", {}),
    ("/api/content/page?draft_t%6Fken=example", {}),
    ("/api/content/page", {"X-MDHAPS-Session": "1"}),
    ("/api/content/page", {"X-API-Key": "example"}),
    ("/api/content/page", {"Authorization": "Bearer example"}),
])
async def test_private_reads_override_a_public_cache_policy(site, path, headers):
    response = await site.get(path, headers=headers)
    assert response.headers["cache-control"] == "private, no-store"


async def test_uploads_are_sandboxed_and_tls_is_preserved_across_the_proxy(site):
    upload = await site.get("/uploads/file.svg", headers={"X-Forwarded-Proto": "https"})
    assert upload.headers["content-security-policy"] == "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    assert upload.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
    assert "X-MDHAPS-Session" not in upload.headers["vary"]
    assert "strict-transport-security" in (await site.get("https://test/")).headers


async def test_response_chunks_reach_the_transport_immediately():
    messages = []

    async def send(message):
        messages.append(message)

    async def receive():
        raise AssertionError("The header middleware must not consume the request body")

    async def stream(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        assert messages[0]["status"] == 200
        await send({"type": "http.response.body", "body": b"a", "more_body": True})
        assert messages[1]["body"] == b"a"
        await send({"type": "http.response.body", "body": b"b"})

    await ResponseHeadersMiddleware(stream)(
        {"type": "http", "path": "/api/stream", "headers": []}, receive, send
    )
    assert [m["body"] for m in messages[1:]] == [b"a", b"b"]


async def test_non_http_asgi_messages_are_not_modified():
    event = {"type": "lifespan.startup.complete"}
    messages = []

    async def send(message):
        messages.append(message)

    async def app(scope, receive, send):
        await send(event)

    await ResponseHeadersMiddleware(app)({"type": "lifespan"}, None, send)
    assert messages == [event]
