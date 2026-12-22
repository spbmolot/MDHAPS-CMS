"""Plugin routes: /api/ext/<slug>/<path> goes to the plugin's handler.

The API checks who may call the route (the plugin declares public / user /
editor / admin); the plugin host only runs it.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.plugin import Plugin
from app.db.session import get_session
from app.security.auth import TokenData, bearer_scheme, get_current_user_optional
from app.security.permissions import FLEET_CLIENT
from app.services.plugins import (
    Caller,
    PluginHostUnavailable,
    effective_settings,
    get_plugin_host,
    match_route,
)

logger = get_logger(__name__)
router = APIRouter()

MAX_BODY_BYTES = 1024 * 1024
FORWARDED_REQUEST_HEADERS = ("content-type", "accept", "accept-language", "user-agent")
FORWARDED_RESPONSE_HEADERS = (
    "content-type",
    "cache-control",
    "content-disposition",
    "etag",
    "last-modified",
    "location",
)


def can_call_route(user: TokenData, auth: str) -> bool:
    """Both action discovery and dispatch enforce the plugin's route policy."""
    if user.role == FLEET_CLIENT:
        # An agency account has no access to control-plane CMS plugins.
        return False
    if auth == "public":
        return True
    if user.auth_type != "user":
        return False
    if auth == "user":
        return True
    if auth == "editor":
        return user.can("plugins:use")
    if auth == "admin":
        return user.can("plugins:manage")
    return False


@router.get("/{slug}/{path:path}")
@router.post("/{slug}/{path:path}")
@router.put("/{slug}/{path:path}")
@router.patch("/{slug}/{path:path}")
@router.delete("/{slug}/{path:path}")
async def call_plugin_route(
    slug: str,
    path: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    user: Optional[TokenData] = Depends(get_current_user_optional),
) -> Response:
    not_found = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    plugin = (await session.execute(select(Plugin).where(Plugin.slug == slug))).scalar_one_or_none()
    if not plugin or not plugin.is_enabled or not plugin.is_available or plugin.load_error:
        raise not_found
    route = match_route((plugin.manifest or {}).get("routes", []), request.method, f"/{path}")
    if route is None:
        raise not_found

    # Who is calling: an invalid credential is a 401 even on public routes (the client should refresh)
    if route["auth"] != "public":
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not authenticated",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not can_call_route(user, route["auth"]):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed")
    elif user is not None and user.role == FLEET_CLIENT:
        # Public routes see the same caller as for an anonymous visitor.
        user = credentials = None

    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Body too large")
    body: object = None
    if raw:
        text = raw.decode("utf-8", errors="replace")
        body = text
        if request.headers.get("content-type", "").startswith("application/json"):
            try:
                body = json.loads(text)
            except ValueError as e:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON") from e

    host = get_plugin_host()
    if host is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Plugins are unavailable")
    try:
        result = await host.run_route(
            slug,
            effective_settings(plugin),
            {
                "method": request.method,
                "path": f"/{path}",
                "query": dict(request.query_params),
                "headers": {k: v for k, v in request.headers.items() if k.lower() in FORWARDED_REQUEST_HEADERS},
                "body": body,
            },
            Caller(user, credentials.credentials if credentials else None),
        )
    except PluginHostUnavailable as e:
        logger.error("Plugin route: host unavailable", plugin=slug, error=str(e))
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Plugins are unavailable") from e

    headers = {k: v for k, v in (result.get("headers") or {}).items() if k.lower() in FORWARDED_RESPONSE_HEADERS}
    # Plugin output shares the site's origin with the admin: never let it run scripts
    headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    return Response(content=result.get("body") or "", status_code=int(result.get("status", 200)), headers=headers)
