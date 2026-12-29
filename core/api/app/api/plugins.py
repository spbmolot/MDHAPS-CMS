"""Plugins: registry, enable/disable, settings and UI actions.

Plugins are installed on the server (plugins/<slug>) and loaded by the plugin
host; POST /plugins/sync reads what the host has. Plugin settings may hold API
keys, so all registry endpoints require plugins:manage. Action discovery is separate.
"""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.plugin_routes import can_call_route
from app.core.logging import get_logger
from app.db.models.plugin import Plugin
from app.db.session import get_session
from app.security.auth import TokenData, get_current_user, require_permission
from app.services.extension_contract import check_manifest
from app.services.plugins import (
    AFTER_HOOKS,
    BEFORE_HOOKS,
    PluginHostUnavailable,
    active_plugins,
    effective_settings,
    get_plugin_host,
    mask_secrets,
    resolve_secret_sentinels,
    sync_registry,
    validate_settings,
)

logger = get_logger(__name__)
router = APIRouter()


class PluginResponse(BaseModel):
    id: str
    slug: str
    name: str
    description: str | None
    version: str
    author: str | None
    homepage: str | None
    is_enabled: bool
    # False: the folder is gone from the server; True with load_error: it is there but broken
    is_available: bool
    load_error: str | None
    hooks: list[str]
    routes: list[dict[str, str]]
    content_types: list[str]
    extra_fields: dict[str, list[str]]
    has_settings: bool
    installed_at: datetime
    last_enabled_at: datetime | None


class PluginListResponse(BaseModel):
    items: list[PluginResponse]
    total: int
    enabled_count: int
    # Whether PLUGIN_HOST_URL is set; without it plugins are off
    host_configured: bool


def plugin_to_response(plugin: Plugin) -> PluginResponse:
    manifest = plugin.manifest or {}
    return PluginResponse(
        id=plugin.id,
        slug=plugin.slug,
        name=plugin.name,
        description=plugin.description,
        version=plugin.version,
        author=plugin.author,
        homepage=plugin.homepage,
        is_enabled=plugin.is_enabled,
        is_available=plugin.is_available,
        load_error=plugin.load_error,
        hooks=plugin.hooks or [],
        routes=manifest.get("routes", []),
        content_types=[t["name"] for t in manifest.get("contentTypes", [])],
        extra_fields={
            type_: [f["name"] for f in fields] for type_, fields in manifest.get("fields", {}).items()
        },
        has_settings=bool((plugin.settings_schema or {}).get("properties")),
        installed_at=plugin.installed_at,
        last_enabled_at=plugin.last_enabled_at,
    )


async def get_plugin_or_404(session: AsyncSession, slug: str) -> Plugin:
    plugin = (await session.execute(select(Plugin).where(Plugin.slug == slug))).scalar_one_or_none()
    if not plugin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plugin '{slug}' not found")
    return plugin


def list_response(plugins: list[Plugin]) -> PluginListResponse:
    return PluginListResponse(
        items=[plugin_to_response(p) for p in plugins],
        total=len(plugins),
        enabled_count=sum(1 for p in plugins if p.is_enabled),
        host_configured=get_plugin_host() is not None,
    )


@router.get("", response_model=PluginListResponse)
async def list_plugins(
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> PluginListResponse:
    """Plugins known to the registry (as of the last sync)."""
    plugins = (await session.execute(select(Plugin).order_by(Plugin.slug))).scalars().all()
    return list_response(list(plugins))


@router.post("/check-compatibility")
async def check_plugin_compatibility(
    manifest: dict[str, Any],
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> dict[str, Any]:
    """Check a plugin.json against this API before copying or starting the plugin."""
    return check_manifest("plugin", manifest)


@router.post("/sync", response_model=PluginListResponse)
async def sync_plugins(
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> PluginListResponse:
    """Read the installed plugins from the plugin host (after adding one to plugins/ and restarting the host)."""
    host = get_plugin_host()
    if host is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Plugins are off: PLUGIN_HOST_URL and PLUGIN_HOST_SECRET are not set in core/api/.env",
        )
    try:
        plugins = await sync_registry(session, host)
    except PluginHostUnavailable as e:
        logger.error("Plugin sync failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The plugin host is not responding (service mdhaps-plugins)",
        ) from e
    return list_response(plugins)


@router.get("/hooks/available")
async def list_available_hooks(current_user: TokenData = Depends(require_permission("plugins:manage"))) -> dict[str, list[str]]:
    return {"before": list(BEFORE_HOOKS), "after": list(AFTER_HOOKS)}


@router.get("/capabilities")
async def plugin_capabilities(
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(get_current_user),
) -> dict[str, Any]:
    """Admin actions of enabled plugins, filtered by the caller's permissions.

    Any authenticated user may ask: editors build the editor UI from this and
    have no access to the admin-only plugin registry. Same role levels as the
    ext-route checks in app.api.plugin_routes.
    """
    actions = []
    for plugin in await active_plugins(session):
        for action in (plugin.manifest or {}).get("adminActions") or []:
            if not can_call_route(current_user, action["auth"]):
                continue
            actions.append({
                "plugin": plugin.slug,
                "plugin_label": plugin.name,
                "id": action["id"],
                "label": action["label"],
                "labels": action.get("labels") or {},
                "placement": action["placement"],
                "route": action["route"],
                "auth": action["auth"],
            } | ({"ui": action["ui"]} if action.get("ui") else {}))
    return {"actions": actions}


@router.get("/{slug}", response_model=PluginResponse)
async def get_plugin(
    slug: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> PluginResponse:
    return plugin_to_response(await get_plugin_or_404(session, slug))


@router.post("/{slug}/enable", response_model=PluginResponse)
async def enable_plugin(
    slug: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> PluginResponse:
    plugin = await get_plugin_or_404(session, slug)
    check_manifest("plugin", plugin.manifest or {})
    if not plugin.is_available:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Plugin '{slug}' is not installed on the server",
        )
    if plugin.load_error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Plugin '{slug}' failed to load: {plugin.load_error}",
        )
    errors = validate_settings(plugin.settings_schema, effective_settings(plugin))
    if errors:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Fill in the plugin settings first: {'; '.join(errors)}",
        )
    plugin.is_enabled = True
    plugin.last_enabled_at = datetime.now(UTC)
    await session.flush()
    return plugin_to_response(plugin)


@router.post("/{slug}/disable", response_model=PluginResponse)
async def disable_plugin(
    slug: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> PluginResponse:
    plugin = await get_plugin_or_404(session, slug)
    plugin.is_enabled = False
    await session.flush()
    return plugin_to_response(plugin)


@router.get("/{slug}/settings")
async def get_plugin_settings(
    slug: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> dict[str, Any]:
    """Current values (defaults filled in) and the schema the admin renders as a form.

    Values of password-format keys never leave the API: the form shows the mask instead.
    """
    plugin = await get_plugin_or_404(session, slug)
    settings = mask_secrets(plugin.settings_schema, effective_settings(plugin))
    return {"slug": plugin.slug, "settings": settings, "schema": plugin.settings_schema}


@router.put("/{slug}/settings")
async def update_plugin_settings(
    slug: str,
    values: dict[str, Any],
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> dict[str, Any]:
    """Replace the settings; they must match the plugin's schema.

    Password-format keys come back masked: the mask keeps the stored value,
    an empty string clears it, anything else is a new value.
    """
    plugin = await get_plugin_or_404(session, slug)
    values = resolve_secret_sentinels(plugin.settings_schema, values, effective_settings(plugin))
    errors = validate_settings(plugin.settings_schema, values)
    if errors:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="; ".join(errors))
    plugin.settings = {k: v for k, v in values.items() if v is not None}
    await session.flush()
    settings = mask_secrets(plugin.settings_schema, effective_settings(plugin))
    return {"slug": plugin.slug, "settings": settings, "schema": plugin.settings_schema}


@router.delete("/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def forget_plugin(
    slug: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("plugins:manage")),
) -> None:
    """Drop a plugin whose folder was removed from the server (with its settings)."""
    plugin = await get_plugin_or_404(session, slug)
    if plugin.is_available:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Plugin '{slug}' is installed: remove plugins/{slug} on the server first, then sync",
        )
    await session.delete(plugin)
