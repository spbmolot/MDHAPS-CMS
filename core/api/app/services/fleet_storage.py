"""Private storage checks for an isolated Fleet site."""
import asyncio
import hashlib
import json
import os
import re
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


class FleetError(Exception):
    """Only the short operation code is safe for public responses."""


@dataclass(frozen=True)
class Prepared:
    """Process-local receipt. Only the originating installation may consume it."""

    archive: Path
    sha256: str
    database: str
    submissions: str
    installation: str


def _safe(path: Path) -> Path:
    if path.is_symlink() or path.resolve() != path:
        raise FleetError("invalid_site")
    return path


def _private(path: Path) -> Path:
    if not _safe(path).is_file() or path.stat().st_nlink != 1:
        raise FleetError("invalid_site")
    return path


def digest(path: Path) -> str:
    with _private(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _settings(path: Path) -> dict[str, str | None]:
    values = dotenv_values(_private(path / "core/api/.env"), interpolate=False)
    # Pydantic reads keys case-insensitively and python-dotenv expands variables.
    normalized = {name.upper(): value for name, value in values.items()}
    if len(normalized) != len(values):
        raise FleetError("invalid_site")
    return normalized


def _database(settings: dict[str, str | None]) -> URL:
    address = settings.get("DATABASE_URL")
    if not address or "${" in address:
        raise FleetError("invalid_site")
    try:
        return make_url(address)
    except (ArgumentError, ValueError):
        raise FleetError("invalid_site") from None


def _postgres_key(url: URL) -> tuple[str, int, str | None]:
    host = (url.host or "").lower().rstrip(".")
    if host in {"localhost", "::1"}:
        host = "127.0.0.1"
    return host, url.port or 5432, url.database


@dataclass(frozen=True)
class Storage:
    site: Path
    url: URL = field(repr=False)

    @property
    def kind(self) -> str:
        return self.url.get_backend_name()


def inspect(path: Path) -> Storage:
    for folder in ("backups", "config", "content/uploads", "plugins"):
        _safe(path / folder)
    settings = _settings(path)
    if settings.keys() & {
        "CONFIG_DIR",
        "UPLOADS_DIR",
        "BACKUPS_DIR",
        "MDHAPS_OFFSITE_DIR",
        "MDHAPS_BACKUP_KEY_FILE",
    }:
        raise FleetError("invalid_site")
    url = _database(settings)
    if url.drivername == "sqlite+aiosqlite":
        expected = _private(path / "data/site.db")
        if (
            not url.database
            or url.host
            or url.username
            or url.password
            or url.port
            or url.query
            or (path / "core/api" / url.database).resolve() != expected
        ):
            raise FleetError("invalid_site")
    elif url.drivername == "postgresql+asyncpg":
        if (
            not url.username
            or not url.host
            or not url.database
            or not re.fullmatch(r"[a-zA-Z0-9_.:-]+", url.host)
            or not re.fullmatch(r"[a-zA-Z0-9_-]+", url.database)
            or not 0 < (url.port if url.port is not None else 5432) <= 65535
            or url.query.keys() - {"sslmode"}
            or url.query.get("sslmode", "prefer")
            not in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}
        ):
            raise FleetError("invalid_site")
    else:
        raise FleetError("invalid_site")

    # Reject reused credentials and databases without connecting to a sibling.
    for directory in path.parent.iterdir():
        if directory == path or not (directory / "instance.json").is_file():
            continue
        other = _settings(directory)
        for key in ("SECRET_KEY", "JWT_SECRET_KEY", "PLUGIN_HOST_SECRET", "REVALIDATE_SECRET"):
            if settings.get(key) and other.get(key) == settings[key]:
                raise FleetError("invalid_site")
        if url.get_backend_name() == "postgresql":
            sibling = _database(other)
            if sibling.get_backend_name() == "postgresql" and _postgres_key(
                sibling
            ) == _postgres_key(url):
                raise FleetError("invalid_site")
    return Storage(path, url)


def installation(path: Path) -> str:
    """Bind the proof to a site generation, its versions and the selected database."""
    parts = [
        path / "instance.json",
        path / "core/api/.env",
        path / "package.json",
        *sorted(path.glob("themes/*/theme.json")),
        *sorted(path.glob("plugins/*/plugin.json")),
    ]
    h = hashlib.sha256()
    for file in parts:
        h.update(file.relative_to(path).as_posix().encode())
        h.update(bytes.fromhex(digest(file)))
    return h.hexdigest()


def check_files(storage: Storage, proof: Prepared) -> None:
    path = storage.site
    if storage.kind != proof.database or installation(path) != proof.installation:
        raise FleetError("site_changed")
    try:
        if proof.archive.parent != path / "backups" or digest(proof.archive) != proof.sha256:
            raise FleetError("backup_invalid")
    except (OSError, FleetError):
        raise FleetError("backup_invalid") from None


# The optional switch callback runs under a short writer lock. Only a stopped
# SQLite migration on Windows needs to release the database file handle early.
Switch = Callable[[Callable[[], None]], None]


def _entry(row: object) -> bytes:
    return json.dumps(row, separators=(",", ":"), default=str).encode("utf-8") + b"\n"


def _check(
    value: str, proof: Prepared | None, apply: Switch | None, release: Callable[[], None]
) -> str:
    if proof and value != proof.submissions:
        raise FleetError("submissions_changed")
    if apply:
        apply(release)
    return value


async def _postgres(url: URL, proof: Prepared | None, apply: Switch | None) -> str:
    import asyncpg  # type: ignore[import-untyped]

    # Never use the controller's connection pool, service file or search path.
    db = await asyncpg.connect(
        host=url.host,
        port=url.port or 5432,
        database=url.database,
        user=url.username,
        password=url.password or "",
        passfile=os.devnull,
        ssl=url.query.get("sslmode", "prefer"),
        timeout=10,
        command_timeout=30,
        server_settings={"search_path": "pg_catalog"},
    )
    try:
        async with db.transaction():
            h = hashlib.sha256()
            if await db.fetchval("SELECT to_regclass('public.form_leads') IS NOT NULL"):
                if apply:
                    await db.execute("LOCK TABLE public.form_leads IN SHARE MODE NOWAIT")
                async for row in db.cursor(
                    "SELECT id, version, updated_at FROM public.form_leads ORDER BY id"
                ):
                    h.update(_entry(tuple(row)))
            return _check(h.hexdigest(), proof, apply, lambda: None)
    finally:
        await db.close(timeout=5)


def submissions(
    storage: Storage,
    proof: Prepared | None = None,
    apply: Switch | None = None,
) -> str:
    """Compare IDs and revisions, never payloads. Hold writers until the switch finishes."""
    if proof:
        check_files(storage, proof)
    try:
        if storage.kind == "postgresql":
            return asyncio.run(_postgres(storage.url, proof, apply))
        h = hashlib.sha256()
        file = _private(storage.site / "data/site.db")
        mode = "rw" if apply else "ro"
        with closing(sqlite3.connect(file.as_uri() + "?mode=" + mode, uri=True)) as db:
            db.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
            if db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='form_leads'"
            ).fetchone():
                for row in db.execute("SELECT id, version, updated_at FROM form_leads ORDER BY id"):
                    h.update(_entry(row))
            return _check(h.hexdigest(), proof, apply, db.close)
    except FleetError:
        raise
    except Exception:
        # Driver errors can contain role names, paths, hostnames or connection strings.
        raise FleetError("update_failed" if proof else "backup_failed") from None
