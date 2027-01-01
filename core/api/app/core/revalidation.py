"""Theme (Next.js) cache revalidation.

The API calls the theme's PUT or POST /api/revalidate route over HTTP. It is enabled
when THEME_REVALIDATE_URL and REVALIDATE_SECRET are set; the theme must be
started with the same REVALIDATE_SECRET.

Tags must match the ones @mdhaps/sdk puts on fetches (packages/sdk/src/server.ts):
    content, content-{type}, content-{type}-{slug}
"""

import asyncio
import ssl
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from http.cookiejar import DefaultCookiePolicy
from threading import Lock

import httpx

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

ALL_CONTENT_TAG = "content"
UNSUPPORTED_BATCH = {400, 404, 405, 422}
_tls: ssl.SSLContext | None = None
_tls_lock = Lock()
_worker: ContextVar[tuple[str, str, httpx.AsyncClient] | None] = ContextVar(
    "theme_revalidation_client", default=None
)


def _tls_context() -> ssl.SSLContext:
    # Loading the trusted CA bundle for every job can block the scheduler.
    # TLS configuration can be shared across loops, sockets cannot.
    global _tls
    with _tls_lock:
        if _tls is None:
            _tls = httpx.create_ssl_context()
        return _tls


async def _client(secret: str) -> httpx.AsyncClient:
    context = _tls or await asyncio.to_thread(_tls_context)
    return httpx.AsyncClient(
        timeout=5, verify=context, trust_env=True, headers={"x-revalidate-secret": secret}
    )


class _NoCookies(DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        # The secret header is the only credential of the revalidation worker.
        return False


@asynccontextmanager
async def worker_client():
    """Keep connections within one theme worker and close them on cancellation."""
    settings = get_settings()
    url, secret = settings.theme_revalidate_url, settings.revalidate_secret
    if not url or not secret:
        yield
        return
    try:
        client = await _client(secret)
    except Exception as exc:
        # Leave the ordinary per-job error handling and retry schedule in place.
        logger.warning("Theme connection pool unavailable", error=type(exc).__name__)
        client = None
    if client is None:
        yield
        return
    client.cookies.jar.set_policy(_NoCookies())
    async with client:
        token = _worker.set((url, secret, client))
        try:
            yield
        finally:
            _worker.reset(token)


@asynccontextmanager
async def _connection(url: str, secret: str):
    worker = _worker.get()
    if worker is not None and worker[:2] == (url, secret):
        yield worker[2]
    else:
        async with await _client(secret) as client:
            yield client


def content_type_tag(content_type: str) -> str:
    return f"content-{content_type}"


def content_slug_tag(content_type: str, slug: str) -> str:
    return f"content-{content_type}-{slug}"


async def _post(client: httpx.AsyncClient, url: str, kind: str, value: str | None) -> bool:
    params = {"type": kind}
    if value is not None:
        params["value"] = value

    try:
        response = await client.post(url, params=params)
        if response.is_success:
            return True
        logger.warning(
            "Theme revalidation rejected", kind=kind, value=value, status=response.status_code
        )
    except httpx.HTTPError as e:
        logger.warning("Theme revalidation failed", kind=kind, value=value, error=type(e).__name__)
    return False


async def _revalidate(kind: str, value: str | None = None) -> bool:
    """Ask the theme to revalidate one tag or path. Returns False if it did not."""
    settings = get_settings()
    url, secret = settings.theme_revalidate_url, settings.revalidate_secret
    if not url or not secret:
        return False
    async with _connection(url, secret) as client:
        return await _post(client, url, kind, value)


async def revalidate_tag(tag: str) -> bool:
    return await _revalidate("tag", tag)


async def revalidate_path(path: str) -> bool:
    return await _revalidate("path", path)


async def revalidate_all() -> bool:
    return await _revalidate("all")


@dataclass
class RevalidationResult:
    revalidated: list[str]
    failed: list[str]


async def revalidate_content(
    content_type: str, slug: str, previous_slug: str | None = None
) -> RevalidationResult:
    """Report the tags actually accepted, including partial failures."""
    tags = [content_slug_tag(content_type, slug), content_type_tag(content_type), ALL_CONTENT_TAG]
    if previous_slug and previous_slug != slug:
        tags.insert(1, content_slug_tag(content_type, previous_slug))

    settings = get_settings()
    url, secret = settings.theme_revalidate_url, settings.revalidate_secret
    if not url or not secret:
        return RevalidationResult([], tags)

    async with _connection(url, secret) as client:
        try:
            response = await client.put(url, json={"type": "tags", "value": tags})
        except httpx.HTTPError as exc:
            logger.warning("Theme batch revalidation failed", error=type(exc).__name__)
            return RevalidationResult([], tags)
        if response.is_success:
            return RevalidationResult(tags, [])
        if response.status_code not in UNSUPPORTED_BATCH:
            # Do not multiply requests on authentication failures or outages.
            logger.warning("Theme batch revalidation rejected", status=response.status_code)
            return RevalidationResult([], tags)

        # Older themes only implement POST. Report individual failures so the
        # caller can retain the durable job even after a partially accepted set.
        result = RevalidationResult([], [])
        for tag in tags:
            accepted = await _post(client, url, "tag", tag)
            (result.revalidated if accepted else result.failed).append(tag)
        return result
