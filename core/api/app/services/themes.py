"""Installed themes, deployed runtime and release checks shared with the scheduler."""
import json
import os
import re
import stat
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any, BinaryIO
from urllib.parse import urljoin

import httpx
from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.db.core_models import Content
from app.db.models.translation import ContentTranslation
from app.schemas.site_profile import ThemeSettingsUpdate
from app.services.content_types import CONTAINER_BLOCKS, MAX_CONTAINER_DEPTH
from app.services.extension_contract import check_manifest

logger = get_logger(__name__)


def _theme_settings_file(settings: Settings) -> Path:
    return settings.config_dir / "theme-settings.json"


def load_theme_settings(settings: Settings, *, writing: bool = False) -> dict[str, Any]:
    path = _theme_settings_file(settings)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("active", "default"), str):
            raise ValueError("Invalid theme settings")
        if any(not isinstance(data.get(key, {}), dict) for key in ("overrides", "stylesByTheme")):
            raise ValueError("Invalid theme overrides")
    except FileNotFoundError:
        data = {}
    except (ValueError, OSError) as e:
        if writing:
            raise HTTPException(503, "Cannot safely update the existing theme settings") from e
        logger.warning("theme-settings.json unreadable, using defaults", error=str(e))
        data = {}
    return {
        "active": data.get("active") or "default",
        "overrides": data.get("overrides") or {},
        "stylesByTheme": data.get("stylesByTheme") or {},
    }


@contextmanager
def edit_theme_settings(settings: Settings) -> Iterator[dict[str, Any]]:
    """Serialize read/check/replace across API workers, including theme switches."""
    path = _theme_settings_file(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Lock a stable sibling, not the settings inode replaced on each save.
    with (path.parent / ".theme-settings-write.lock").open("a+b") as stream:
        try:
            if sys.platform == "win32":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise HTTPException(409, "Theme settings are being updated") from exc
        stored = load_theme_settings(settings, writing=True)
        yield stored
        save_theme_settings(settings, stored)


def save_theme_settings(settings: Settings, data: dict[str, Any]) -> None:
    """Write atomically: a crash mid-write must not leave a truncated file."""
    path = _theme_settings_file(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".theme-settings-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Theme discovery
# ---------------------------------------------------------------------------


_BUILTIN_THEMES = Path(__file__).resolve().parents[4] / "themes"


def themes_dir(settings: Settings) -> Path:
    """Directory with theme folders; env THEMES_DIR or <repo>/themes."""
    env_dir = os.environ.get("THEMES_DIR")
    return Path(env_dir) if env_dir else _BUILTIN_THEMES


def scan_themes(settings: Settings) -> dict[str, dict[str, Any]]:
    """Map of directory name -> parsed theme.json for every valid theme found."""
    root = themes_dir(settings)
    found: dict[str, dict[str, Any]] = {}
    if not root.is_dir():
        return found
    for child in sorted(root.iterdir()):
        manifest_path = child / "theme.json"
        if not child.is_dir() or not manifest_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(
                "Skipping theme with unreadable theme.json", theme=child.name, error=str(e)
            )
            continue
        if not isinstance(manifest, dict):
            continue
        manifest["_dir"] = child.name
        found[child.name] = manifest
    return found


# One active theme per installation. Cache only the validated presentation
# defaults, never the administrator's overrides or a publication/preview decision.
_defaults_lock = Lock()
_defaults_cache: dict[tuple[object, ...], dict[str, Any]] = {}


def _read_defaults(stream: BinaryIO) -> dict[str, Any]:
    manifest = json.loads(stream.read().decode("utf-8"))
    fields = manifest.get("settings") if isinstance(manifest, dict) else None
    if not isinstance(fields, dict):
        return {}
    defaults = {
        key: spec["default"]
        for key, spec in fields.items()
        if key in ("siteName", "footerText", "socialLinks")
        and isinstance(spec, dict)
        and "default" in spec
    }
    return ThemeSettingsUpdate.model_validate(defaults).model_dump(exclude_unset=True)


def _version(info: os.stat_result) -> tuple[int, ...]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _redirected(info: os.stat_result) -> bool:
    # Windows directory junctions are reparse points but need not be symlinks.
    return stat.S_ISLNK(info.st_mode) or (
        sys.platform == "win32" and bool(info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    )


def public_theme_defaults(settings: Settings, active: str) -> dict[str, Any]:
    """Only read an installed theme, using its exact directory name even on Windows."""
    try:
        with os.scandir(themes_dir(settings)) as entries:
            child = next((item for item in entries if item.name == active), None)
            if child is None or not child.is_dir(follow_symlinks=False):
                return {}
            if _redirected(child.stat(follow_symlinks=False)):
                return {}
            path = Path(child.path).absolute() / "theme.json"
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or _redirected(info):
            return {}
        # Reopen even on a hit. A missing file or revoked permission must never
        # serve old defaults. File identity distinguishes atomic replacements
        # that preserve the size and modification time.
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            # Filesystems without stable IDs can still serve a fresh read.
            identifiable = bool(info.st_ino and opened.st_ino)
            if not stat.S_ISREG(opened.st_mode) or (identifiable and opened.st_ino != info.st_ino):
                return {}
            key = (str(path), _version(info), _version(opened))
            with _defaults_lock:
                cached = _defaults_cache.get(key)
            if cached is not None and identifiable:
                return deepcopy(cached)
            values = _read_defaults(stream)
            if _version(os.fstat(stream.fileno())) != _version(opened):
                return {}
            if _version(path.lstat()) != _version(info):
                return {}
        if identifiable:
            with _defaults_lock:
                _defaults_cache.clear()
                _defaults_cache[key] = deepcopy(values)
        return values
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError) as exc:
        logger.warning("Unable to load public theme defaults", error=type(exc).__name__)
        return {}


def get_active_manifest(settings: Settings) -> tuple[str, dict[str, Any] | None]:
    """Active theme dir name and its manifest (None if not found on disk)."""
    active = load_theme_settings(settings)["active"]
    manifest = scan_themes(settings).get(active)
    if manifest is not None:
        check_manifest("theme", manifest)
    return active, manifest


# Theme authors opt into preview for types that actually implement it. Tokens
# must never be handed to another origin, arbitrary query, or admin endpoint.
_PREVIEW_PATH = re.compile(
    r"(?:/\[locale\])?(?:/[a-zA-Z0-9_-]+)*/\[slug\](?:\?lang=\[locale\])?"
)


def preview_routes(manifest: dict[str, Any] | None) -> dict[str, str]:
    raw = (manifest or {}).get("previewRoutes")
    if not isinstance(raw, dict):
        return {}
    result = {}
    for kind, path in raw.items():
        if (
            isinstance(kind, str)
            and re.fullmatch(r"[a-z][a-z0-9_-]{0,99}", kind)
            and isinstance(path, str)
            and len(path) <= 256
            and _PREVIEW_PATH.fullmatch(path)
            and path.count("[locale]") <= 1
            and path.removeprefix("/[locale]").split("/")[1].lower()
            not in {"admin", "api", "_next", "uploads"}
        ):
            result[kind] = path
    return result


def check_page_slug(theme: str, reserved: list[str], slug: str) -> None:
    if slug in reserved:
        raise HTTPException(409, f"Theme '{theme}' reserves /{slug}. Choose another page slug.")


class BlockSupport(BaseModel):
    theme: str
    version: str
    pageBlocks: list[str]
    reservedSlugs: list[str]
    locales: list[str]

    def check_page(self, slug: str, fields: dict) -> None:
        check_page_slug(self.theme, self.reservedSlugs + self.locales, slug)
        self.check(fields)

    def check(self, fields: dict) -> None:
        blocks = (fields or {}).get("blocks")
        if blocks:
            self._check_blocks(blocks, "blocks", 0)

    def _check_blocks(self, blocks: object, path: str, depth: int) -> None:
        if not isinstance(blocks, list) or not blocks:
            raise HTTPException(409, f"Expected a non-empty list of page blocks at {path}")
        for index, block in enumerate(blocks):
            kind = block.get("type") if isinstance(block, dict) else None
            location = f"{path}.{index}"
            if (
                not isinstance(kind, str)
                or kind not in self.pageBlocks
                or (depth and kind not in CONTAINER_BLOCKS)
                or (kind == "container" and depth >= MAX_CONTAINER_DEPTH)
            ):
                raise HTTPException(409, f"Theme '{self.theme}' cannot display {location} ({kind})")
            if kind == "container":
                self._check_blocks(block.get("blocks"), location + ".blocks", depth + 1)


def block_support(name: str, manifest: dict | None) -> BlockSupport:
    data = manifest or {}

    def strings(key: str) -> list[str]:
        values = data.get(key, [])
        return (
            values if isinstance(values, list) and all(isinstance(v, str) for v in values) else []
        )

    return BlockSupport(
        theme=name,
        version=str(data.get("version", "")),
        pageBlocks=strings("pageBlocks"),
        reservedSlugs=strings("reservedSlugs"),
        locales=strings("locales"),
    )


async def verify_runtime(settings: Settings, expected: BlockSupport) -> None:
    """Only the rendered build can confirm the installed manifest is actually in use."""
    url = settings.theme_runtime_url
    if not url:
        if not settings.theme_revalidate_url:
            return
        url = urljoin(settings.theme_revalidate_url, "theme-runtime")
    try:
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            response = await client.get(url)
            response.raise_for_status()
            actual = BlockSupport.model_validate(response.json())
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        logger.warning("Theme verification failed", theme=expected.theme, error=type(exc).__name__)
        raise HTTPException(
            503, "Cannot verify the deployed theme. Check the theme runtime endpoint."
        ) from None
    if actual != expected:
        raise HTTPException(
            409,
            f"Deployed theme does not match '{expected.theme}' {expected.version}. "
            "Check the running build, routes, locales and page blocks.",
        )


async def check_page_release(
    session: AsyncSession,
    content_type: str,
    fields: dict,
    content_id: str | None = None,
    translations: dict | None = None,
    *,
    slug: str,
) -> None:
    """Validate the effective release, including translations carried over unchanged."""
    if content_type != "page":
        return
    settings = get_settings()
    active, manifest = get_active_manifest(settings)
    if manifest is None:
        raise HTTPException(409, "Active theme manifest is missing")
    support = block_support(active, manifest)
    support.check_page(slug, fields)
    replaced = set()
    for part in (translations or {}).values():
        support.check(part["fields"])
        replaced.add(part["locale_id"])
    if content_id:
        rows = await session.execute(
            select(ContentTranslation.locale_id, ContentTranslation.fields).where(
                ContentTranslation.content_id == content_id,
                ContentTranslation.status == "published",
            )
        )
        for locale_id, values in rows:
            if locale_id not in replaced:
                support.check(values)
    await verify_runtime(settings, support)


async def check_site(session: AsyncSession, support: BlockSupport) -> None:
    live = (Content.content_type_id == "page", Content.status == "published")
    reserved = support.reservedSlugs + support.locales
    if reserved:
        conflict = await session.scalar(
            select(Content.slug).where(*live, Content.slug.in_(reserved)).limit(1)
        )
        if conflict:
            check_page_slug(support.theme, reserved, conflict)
    for query in (
        select(Content.fields).where(*live),
        select(ContentTranslation.fields)
        .join(Content, Content.id == ContentTranslation.content_id)
        .where(*live, ContentTranslation.status == "published"),
    ):
        async for fields in await session.stream_scalars(query.execution_options(yield_per=100)):
            support.check(fields)
