"""Theme discovery and theme settings API.

Themes live as directories with a theme.json manifest under THEMES_DIR
(default: <repo>/themes, resolved relative to the API package). The active
theme name and the admin's overrides of the theme's default settings are
stored in <config_dir>/theme-settings.json. GET /api/settings/theme is
public: the theme site itself reads it to render the header/footer.
"""

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.revalidation import revalidate_all
from app.db.session import get_session
from app.schemas.site_profile import GlobalStyles, LinkItem, ThemeSettingsUpdate
from app.security.auth import TokenData, require_permission
from app.services.extension_contract import check_manifest
from app.services.themes import (
    BlockSupport,
    block_support,
    check_site,
    edit_theme_settings,
    get_active_manifest,
    load_theme_settings,
    preview_routes,
    scan_themes,
    verify_runtime,
)

router = APIRouter()


@router.post("/themes/check-compatibility")
async def check_theme_compatibility(
    manifest: dict[str, Any],
    current_user: TokenData = Depends(require_permission("content:read")),
) -> dict[str, Any]:
    """Check a candidate theme.json without reading files or changing site data."""
    return check_manifest("theme", manifest)


@router.get("/themes/preview-routes")
async def theme_preview_routes(
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:preview")),
) -> dict[str, str]:
    """Local path templates declared by the active theme for content previews."""
    _, manifest = get_active_manifest(settings)
    return preview_routes(manifest)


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
    siteName: str | None
    footerText: str | None
    socialLinks: list[LinkItem]
    menus: dict[str, list[LinkItem]]
    globalStyles: GlobalStyles


class ThemeSettingsPatch(ThemeSettingsUpdate):
    """Optional compare-and-set fields are transport metadata, never part of a site profile."""

    expectedTheme: str | None = Field(None, min_length=1, max_length=200)
    expectedGlobalStyles: GlobalStyles | None = None


_global_styles: TypeAdapter[GlobalStyles] = TypeAdapter(GlobalStyles)


def public_styles(stored: dict[str, Any]) -> GlobalStyles:
    """A manually edited file must not leak arbitrary style properties into the renderer."""
    try:
        return _global_styles.validate_python(stored["stylesByTheme"].get(stored["active"], {}))
    except ValidationError:
        return {}


# ---------------------------------------------------------------------------
# Defaults from the theme manifest
# ---------------------------------------------------------------------------


def manifest_defaults(manifest: dict[str, Any] | None) -> dict[str, Any]:
    """Extract the default settings declared in theme.json, if any."""
    if not manifest:
        return {}
    defaults: dict[str, Any] = {}
    settings_section = manifest.get("settings") or {}
    for key, spec in settings_section.items():
        if isinstance(spec, dict) and "default" in spec:
            defaults[key] = spec["default"]
    return defaults


def resolve_settings(settings: Settings, stored: dict[str, Any]) -> ThemeSettingsResponse:
    active = stored["active"]
    manifest = scan_themes(settings).get(active)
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
        globalStyles=public_styles(stored),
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
    check_manifest("theme", manifest)
    support = block_support(data.name, manifest)
    await check_site(session, support)
    await verify_runtime(settings, support)
    if dry_run:
        return await list_themes(settings=settings, current_user=current_user)
    with edit_theme_settings(settings) as stored:
        stored["active"] = data.name
    background.add_task(revalidate_all)
    return await list_themes(settings=settings, current_user=current_user)


# Reading overrides and scanning theme manifests are synchronous file operations.
# Run them in FastAPI's thread pool, outside the event loop serving public pages.
@router.get("/settings/theme", response_model=ThemeSettingsResponse)
def get_theme_settings(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> ThemeSettingsResponse:
    """Public: the resolved theme settings the site should render with.

    Values are the admin's overrides where set, else the theme.json defaults.
    Only presentation data (site name, menus, footer) — safe to expose.
    """
    response.headers["Cache-Control"] = "no-cache"
    return resolve_settings(settings, load_theme_settings(settings))


@router.put("/settings/theme", response_model=ThemeSettingsResponse)
async def update_theme_settings(
    data: ThemeSettingsPatch,
    background: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("themes:manage", "settings:manage")),
) -> ThemeSettingsResponse:
    """Merge-update the theme settings overrides. Admin only.

    Partial: a PUT with only siteName does not touch menus or socialLinks.
    """
    styles_changed = "globalStyles" in data.model_fields_set
    overrides = data.model_dump(
        include={"siteName", "footerText", "socialLinks", "menus"}, exclude_none=True
    )
    if styles_changed and not current_user.can("settings:manage"):
        raise HTTPException(403, "Insufficient permissions")
    if (overrides or not styles_changed) and not current_user.can("themes:manage"):
        raise HTTPException(403, "Insufficient permissions")
    with edit_theme_settings(settings) as stored:
        if data.expectedTheme is not None and stored["active"] != data.expectedTheme:
            raise HTTPException(409, "active_theme_changed")
        if (
            data.expectedGlobalStyles is not None
            and public_styles(stored) != data.expectedGlobalStyles
        ):
            raise HTTPException(409, "global_styles_changed")
        stored["overrides"].update(overrides)
        if styles_changed:
            stored["stylesByTheme"][stored["active"]] = data.globalStyles
        result = resolve_settings(settings, stored)
    background.add_task(revalidate_all)
    return result
