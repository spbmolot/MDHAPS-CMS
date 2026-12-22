"""Control-plane state only. Never open a customer's CMS database here."""

import os
import sqlite3
from contextlib import closing, contextmanager, nullcontext
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.schemas.fleet import Backup, Brand, Event, FleetAccess, NewSite, Run, Site
from app.security.permissions import FLEET_CLIENT
from app.services import fleet_ops


def issue(status: int, code: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": code.replace("_", " ").capitalize()})


def manager(role: str, permissions: set[str]) -> bool:
    return role in ("super_admin", "admin") and {"users:manage", "settings:manage"} <= permissions


def context(root: Path | None, role: str, permissions: set[str]) -> FleetAccess | None:
    if not root:
        return None
    manage = manager(role, permissions)
    if not manage and role != FLEET_CLIENT:
        return None
    try:
        brand = branding(root)
    except HTTPException:
        # A storage outage must not lock the operator out of the main CMS.
        brand = Brand()
    return FleetAccess(manage=manage, brand=brand)


@contextmanager
def _registry(root: Path):
    # This SQLite catalog is private to one local console, independent of its
    # CMS schema. Keep transactions short and never hold one while executing.
    try:
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        path = root / "registry.sqlite3"
        if path.resolve() != path:
            raise issue(503, "invalid_registry")
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS branding(id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS projects("
                "id TEXT PRIMARY KEY, domain TEXT UNIQUE, pending_domain TEXT, data TEXT NOT NULL)"
            )
            yield db
    except (sqlite3.Error, OSError, ValidationError) as exc:
        raise issue(503, "registry_unavailable") from exc


def branding(root: Path, change: Brand | None = None) -> Brand:
    if change is None and not (root / "registry.sqlite3").exists():
        return Brand()
    with _registry(root) as db:
        if change:
            db.execute("INSERT OR REPLACE INTO branding VALUES(1,?)", (change.model_dump_json(),))
            return change
        row = db.execute("SELECT data FROM branding WHERE id=1").fetchone()
        return Brand.model_validate_json(row[0]) if row else Brand()


@contextmanager
def _lock(root: Path, key: str):
    """A process death releases the lock, even for a long installation."""
    try:
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        path = root / f".{key}.lock"
        if path.resolve() != path:
            raise issue(503, "invalid_registry")
        with path.open("a+b") as stream:
            try:
                if os.name == "nt":
                    import msvcrt

                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise issue(409, "site_busy") from exc
            # Closing the file releases the lock on both platforms.
            yield
    except OSError as exc:
        raise issue(503, "registry_unavailable") from exc


def _load(db: sqlite3.Connection, site_id: str) -> Site:
    row = db.execute("SELECT data FROM projects WHERE id=?", (site_id,)).fetchone()
    if not row:
        raise issue(404, "site_not_found")
    return Site.model_validate_json(row[0])


def _store(db: sqlite3.Connection, site: Site, pending: str | None = None) -> None:
    db.execute(
        "INSERT INTO projects VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
        "data=excluded.data, domain=excluded.domain, pending_domain=excluded.pending_domain",
        (site.id, site.domain, pending, site.model_dump_json()),
    )


def _record(site: Site, actor: str, action: str, ok: bool, message: str | None = None) -> None:
    event = Event(actor_id=actor, action=action, at=datetime.now(UTC), ok=ok, message=message)
    site.history = [event, *site.history[:19]]


def _recover(db: sqlite3.Connection, root: Path, site: Site) -> None:
    if not site.busy:
        return
    try:
        with _lock(root, "site-" + site.id):
            # A busy row with no owning OS process means the worker died.
            _record(site, "system", site.busy, False, "interrupted")
            site.busy = None
            site.status = "unknown"
            site.message = "interrupted"
            _store(db, site)
    except HTTPException as exc:
        if exc.status_code != 409:
            raise


def projects(root: Path, client_id: str | None = None) -> list[Site]:
    with _registry(root) as db:
        items = []
        for (data,) in db.execute("SELECT data FROM projects ORDER BY id").fetchall():
            site = Site.model_validate_json(data)
            if client_id is not None:
                if client_id not in site.client_ids:
                    continue
                site.client_ids = []
                site.history = []
                site.busy = site.message = None
            else:
                _recover(db, root, site)
            items.append(site)
        return items


def set_access(root: Path, site_id: str, members: list[str], actor: str) -> Site:
    with _lock(root, "site-" + site_id), _registry(root) as db:
        site = _load(db, site_id)
        site.client_ids = members
        _record(site, actor, "access", True)
        _store(db, site)
        return site


def backups(root: Path, site_id: str) -> list[Backup]:
    with _lock(root, "site-" + site_id):
        with _registry(root) as db:
            _load(db, site_id)
        try:
            return [Backup.model_validate(item) for item in fleet_ops.backups(root, site_id)]
        except Exception as exc:
            raise issue(502, "backup_list_failed") from exc


def _reserve(db: sqlite3.Connection, site_id: str, request: Run, new: NewSite | None) -> Site:
    if new:
        if db.execute("SELECT 1 FROM projects WHERE id=?", (site_id,)).fetchone():
            raise issue(409, "site_exists")
        site = Site(**new.model_dump())
    else:
        site = _load(db, site_id)
        if request.action == "provision" and site.provisioned:
            raise issue(409, "already_provisioned")
        if request.action != "provision" and not site.provisioned:
            raise issue(409, "not_installed")
    domain = request.domain if request.action == "domain" else site.domain
    if request.action == "certificate" and not domain:
        raise issue(409, "domain_required")
    # Reserve the old and proposed names until the operator finishes. A failed
    # change keeps the working name, URL and certificate of the existing site.
    if (
        domain
        and db.execute(
            "SELECT 1 FROM projects WHERE id<>? AND (domain=? OR pending_domain=?)",
            (site_id, domain, domain),
        ).fetchone()
    ):
        raise issue(409, "domain_in_use")
    site.busy = request.action
    _store(db, site, domain)
    return site


def _provision_id(db: sqlite3.Connection, site_id: str) -> str:
    """Retry our own interrupted setup without adopting a pre-existing site."""
    db.execute("CREATE TABLE IF NOT EXISTS provisioning(id TEXT PRIMARY KEY, token TEXT NOT NULL)")
    row = db.execute("SELECT token FROM provisioning WHERE id=?", (site_id,)).fetchone()
    if row:
        return row[0]
    token = uuid4().hex
    db.execute("INSERT INTO provisioning VALUES(?,?)", (site_id, token))
    return token


def _execute(root: Path, site: Site, request: Run, provision_id: str | None) -> Site:
    domain = request.domain if request.action == "domain" else site.domain
    command = "create" if request.action == "provision" else request.action
    installation = {"id": site.id, "name": site.name, "template": site.template, "domain": domain}
    if provision_id:
        installation["provision_id"] = provision_id
    result = fleet_ops.execute(root, installation, command)
    cert = result["certificate"]
    # Explicit projection. Never copy arbitrary runner output to the console.
    return Site(
        **site.model_dump(include={"id", "name", "template", "client_ids", "history"}),
        domain=domain,
        status=result["health"],
        provisioned=True,
        url=result.get("url"),
        admin_url=result.get("admin_url"),
        cms_version=result.get("cms_version"),
        theme_version=result.get("theme_version"),
        plugins_version=result.get("plugins_version"),
        restart_required=result["restart_required"],
        checked_at=datetime.now(UTC),
        message=result.get("message"),
        certificate_status=cert["status"],
        certificate_expires_at=cert.get("expires_at"),
        last_backup_at=result.get("last_backup_at"),
        backups=result["backup_count"],
    )


def run(root: Path, site_id: str, actor: str, request: Run, new: NewSite | None = None) -> Site:
    # Provisioning allocates a set of ports shared by the host. Other actions
    # can run concurrently on distinct installations, never twice on one site.
    install = request.action == "provision"
    with _lock(root, "site-" + site_id), _lock(root, "install") if install else nullcontext():
        with _registry(root) as db:
            site = _reserve(db, site_id, request, new)
            provision_id = _provision_id(db, site_id) if install else None
        try:
            updated = _execute(root, site, request, provision_id)
        except Exception as exc:
            # A subprocess can include a password, path or an entire .env in
            # its exception text. Only expose a known, non-sensitive code.
            code = str(exc) if isinstance(exc, fleet_ops.FleetError) else ""
            if code not in {
                "invalid_site",
                "provision_failed",
                "not_installed",
                "backup_failed",
                "check_failed",
                "update_failed",
                "domain_failed",
                "certificate_failed",
            }:
                code = "operation_failed"
            site.busy = None
            site.message = code
            if request.action == "check":
                site.status = "offline"
                site.checked_at = datetime.now(UTC)
            if request.action == "certificate":
                site.certificate_status = "error"
            _record(site, actor, request.action, False, code)
            with _registry(root) as db:
                _store(db, site)
            raise issue(502, code) from None
        _record(updated, actor, request.action, True, updated.message)
        with _registry(root) as db:
            _store(db, updated)
            if install:
                db.execute("DELETE FROM provisioning WHERE id=?", (site_id,))
        return updated
