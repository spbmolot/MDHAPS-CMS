"""Theme (Next.js) cache revalidation.

The API calls the theme's PUT or POST /api/revalidate route over HTTP. It is enabled
when THEME_REVALIDATE_URL and REVALIDATE_SECRET are set; the theme must be
started with the same REVALIDATE_SECRET.

Tags must match the ones @mdhaps/sdk puts on fetches (packages/sdk/src/server.ts):
    content, content-{type}, content-{type}-{slug}
"""

import asyncio
import ssl
from dataclasses import dataclass
from threading import Lock

import httpx

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

ALL_CONTENT_TAG = "content"
UNSUPPORTED_BATCH = {400, 404, 405, 422}
_tls: ssl.SSLContext | None = None
_tls_lock = Lock()


def _tls_context() -> ssl.SSLContext:
    # Loading the trusted CA bundle for every job can block the scheduler.
    # Share only TLS configuration, never sockets bound to another event loop.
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
    if not settings.theme_revalidate_url or not settings.revalidate_secret:
        return False
    async with await _client(settings.revalidate_secret) as client:
        return await _post(client, settings.theme_revalidate_url, kind, value)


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
    url = settings.theme_revalidate_url
    if not url or not settings.revalidate_secret:
        return RevalidationResult([], tags)

    async with await _client(settings.revalidate_secret) as client:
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
