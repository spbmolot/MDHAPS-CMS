"""Theme discovery and theme settings API.

Themes live as directories with a theme.json manifest under THEMES_DIR
(default: <repo>/themes, resolved relative to the API package). The active
theme name and the admin's overrides of the theme's default settings are
stored in <config_dir>/theme-settings.json. GET /api/settings/theme is
public: the theme site itself reads it to render the header/footer.
"""

from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.revalidation import revalidate_all
from app.db.session import get_session
from app.schemas.site_profile import LinkItem, ThemeSettingsUpdate
from app.security.auth import TokenData, require_permission
from app.services.themes import (
    BlockSupport,
    block_support,
    check_site,
    get_active_manifest,
    load_theme_settings,
    save_theme_settings,
    scan_themes,
    verify_runtime,
)

router = APIRouter()


@router.get("/themes/blocks")
async def theme_blocks(
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:read")),
) -> BlockSupport:
    support = block_support(*get_active_manifest(settings))
    return support.model_copy(update={"reservedSlugs": support.reservedSlugs + support.locales})


class ThemeInfo(BaseModel):
    name: str
    version: str
    description: str
    active: bool
    pageBlocks: list[str]
    reservedSlugs: list[str]
    locales: list[str]


class ThemeListResponse(BaseModel):
    themes: list[ThemeInfo]
    active: str


class ActiveThemeUpdate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)


class ThemeSettingsResponse(BaseModel):
    theme: str
    siteName: Optional[str]
    footerText: Optional[str]
    socialLinks: list[LinkItem]
    menus: dict[str, list[LinkItem]]


# ---------------------------------------------------------------------------
# Defaults from the theme manifest
# ---------------------------------------------------------------------------

def manifest_defaults(manifest: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Extract the default settings declared in theme.json, if any."""
    if not manifest:
        return {}
    defaults: dict[str, Any] = {}
    settings_section = manifest.get("settings") or {}
    for key, spec in settings_section.items():
        if isinstance(spec, dict) and "default" in spec:
            defaults[key] = spec["default"]
    return defaults


def resolve_settings(settings: Settings) -> ThemeSettingsResponse:
    stored = load_theme_settings(settings)
    active, manifest = get_active_manifest(settings)
    defaults = manifest_defaults(manifest)
    overrides = stored["overrides"]

    def pick(key: str, fallback: Any) -> Any:
        if key in overrides and overrides[key] is not None:
            return overrides[key]
        value = defaults.get(key)
        return value if value is not None else fallback

    menus_override = overrides.get("menus")
    return ThemeSettingsResponse(
        theme=active,
        siteName=pick("siteName", None),
        footerText=pick("footerText", None),
        socialLinks=pick("socialLinks", []) or [],
        menus=menus_override if isinstance(menus_override, dict) else {},
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/themes", response_model=ThemeListResponse)
async def list_themes(
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("themes:manage")),
) -> ThemeListResponse:
    """List themes discovered on disk. Admin only."""
    stored = load_theme_settings(settings)
    themes = [
        ThemeInfo(
            name=dir_name,
            version=str(manifest.get("version", "")),
            description=str(manifest.get("description", "")),
            pageBlocks=support.pageBlocks,
            reservedSlugs=support.reservedSlugs + support.locales,
            locales=support.locales,
            active=dir_name == stored["active"],
        )
        for dir_name, manifest in scan_themes(settings).items()
        for support in [block_support(dir_name, manifest)]
    ]
    return ThemeListResponse(themes=themes, active=stored["active"])


@router.put("/themes/active", response_model=ThemeListResponse)
async def set_active_theme(
    data: ActiveThemeUpdate,
    background: BackgroundTasks,
    dry_run: bool = False,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("themes:manage")),
) -> ThemeListResponse:
    """Activate a theme. Admin only."""
    manifest = scan_themes(settings).get(data.name)
    if manifest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Theme not found: {data.name}",
        )
    support = block_support(data.name, manifest)
    await check_site(session, support)
    await verify_runtime(settings, support)
    if dry_run:
        return await list_themes(settings=settings, current_user=current_user)
    stored = load_theme_settings(settings)
    stored["active"] = data.name
    save_theme_settings(settings, stored)
    background.add_task(revalidate_all)
    return await list_themes(settings=settings, current_user=current_user)


@router.get("/settings/theme", response_model=ThemeSettingsResponse)
async def get_theme_settings(
    settings: Settings = Depends(get_settings),
) -> ThemeSettingsResponse:
    """Public: the resolved theme settings the site should render with.

    Values are the admin's overrides where set, else the theme.json defaults.
    Only presentation data (site name, menus, footer) — safe to expose.
    """
    return resolve_settings(settings)


@router.put("/settings/theme", response_model=ThemeSettingsResponse)
async def update_theme_settings(
    data: ThemeSettingsUpdate,
    background: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("themes:manage")),
) -> ThemeSettingsResponse:
    """Merge-update the theme settings overrides. Admin only.

    Partial: a PUT with only siteName does not touch menus or socialLinks.
    """
    stored = load_theme_settings(settings)
    overrides = stored["overrides"]
    for key in ("siteName", "footerText", "socialLinks", "menus"):
        value = getattr(data, key)
        if value is None:
            continue
        if key in ("socialLinks",):
            overrides[key] = [item.model_dump() for item in value]
        elif key == "menus":
            overrides[key] = {
                menu_id: [item.model_dump() for item in items]
                for menu_id, items in value.items()
            }
        else:
            overrides[key] = value
    save_theme_settings(settings, stored)
    background.add_task(revalidate_all)
    return resolve_settings(settings)
