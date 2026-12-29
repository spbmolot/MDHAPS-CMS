"""Control-plane state only. Never open a customer's CMS database here."""

import json
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import closing, contextmanager, nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.schemas.fleet import Backup, Brand, Event, FleetAccess, NewSite, Recovery, Run, Site
from app.security.permissions import FLEET_CLIENT
from app.services import fleet_ops, fleet_probe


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
def _registry(root: Path) -> Iterator[sqlite3.Connection]:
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
            db.execute(
                "CREATE TABLE IF NOT EXISTS rollouts("
                "id TEXT PRIMARY KEY, active INTEGER UNIQUE, data TEXT NOT NULL, "
                "actor TEXT NOT NULL, digest TEXT NOT NULL, claimed INTEGER NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS restart_checks("
                "rollout_id TEXT PRIMARY KEY, site_id TEXT NOT NULL, submissions TEXT NOT NULL)"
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
def _lock(root: Path, key: str) -> Iterator[None]:
    """A process death releases the lock, even for a long installation."""
    try:
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        path = root / f".{key}.lock"
        if path.resolve() != path:
            raise issue(503, "invalid_registry")
        with path.open("a+b") as stream:
            try:
                if sys.platform == "win32":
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


def _display(site: Site, reserved: bool = False) -> Site:
    fleet_probe.age(site)
    site.operations = []
    if site.busy:
        return site
    if not site.provisioned:
        site.operations.append("provision")
        return site
    site.operations.extend(["check", "domain"])
    if site.domain:
        site.operations.append("certificate")
        if fleet_probe.runner():
            site.operations.append("probe")
    if reserved:
        site.operations = [action for action in site.operations if action in ("check", "probe")]
        return site
    if site.database != "unknown":
        site.operations.extend(["backup", "restore_check"])
        if not site.reconciliation_required and not site.restart_required:
            site.operations.extend(["update_cms", "update_theme", "update_plugins"])
    return site


def _reserved(db: sqlite3.Connection, site_id: str) -> bool:
    row = db.execute("SELECT data FROM rollouts WHERE active=1").fetchone()
    return bool(row and any(entry["id"] == site_id for entry in json.loads(row[0])["sites"]))


def reconcile(root: Path, site_id: str, actor: str, revision: int) -> Site:
    with _lock(root, "site-" + site_id), _registry(root) as db:
        site = _load(db, site_id)
        if not site.reconciliation_required or site.reconciliation_revision != revision:
            raise issue(409, "stale_revision")
        site.reconciliation_required = False
        site.message = None
        _record(site, actor, "reconcile", True)
        _store(db, site)
        return _display(site, _reserved(db, site.id))


def assignments(root: Path) -> list[tuple[str, list[str]]]:
    """Read the handover scope without creating a registry or recovering busy sites."""
    path = root / "registry.sqlite3"
    try:
        if path.resolve(strict=True) != path or not path.is_file():
            raise issue(503, "invalid_registry")
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            result = []
            for key, data in db.execute("SELECT id, data FROM projects ORDER BY id"):
                site = Site.model_validate_json(data)
                if site.id != key:
                    raise issue(503, "invalid_registry")
                result.append((key, sorted(site.client_ids)))
            return result
    except (sqlite3.Error, OSError, ValidationError, RuntimeError) as exc:
        raise issue(503, "registry_unavailable") from exc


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
                site.operations = []
                site.database = "unknown"
                site.reconciliation_revision = 0
                site.reconciliation_required = False
                site.recovery = None
                site.probe_status = "unknown"
                site.probed_at = None
            else:
                _recover(db, root, site)
                _display(site, _reserved(db, site.id))
            items.append(site)
        return items


def set_access(root: Path, site_id: str, members: list[str], actor: str) -> Site:
    with _lock(root, "site-" + site_id), _registry(root) as db:
        site = _load(db, site_id)
        site.client_ids = members
        _record(site, actor, "access", True)
        _store(db, site)
        return _display(site, _reserved(db, site.id))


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
    if request.action not in ("check", "probe") and _reserved(db, site_id):
        raise issue(409, "rollout_busy")
    if request.action.startswith("update_") and site.reconciliation_required:
        raise issue(409, "submissions_changed")
    if request.action.startswith("update_") and site.restart_required:
        raise issue(409, "restart_required")
    if request.action in ("certificate", "probe") and not domain:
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
        return str(row[0])
    token = uuid4().hex
    db.execute("INSERT INTO provisioning VALUES(?,?)", (site_id, token))
    return token


def _restore(site: Site, archive: Path, sha256: str) -> None:
    from app.services import fleet_recovery

    report = Recovery.model_validate(fleet_recovery.verify(archive, expected_sha256=sha256))
    if set(report.checks) != {
        "database",
        "media",
        "config",
        "imports",
        "search",
        "login",
        "publish",
        "submission",
    }:
        raise fleet_ops.FleetError("recovery_failed")
    site.recovery = report


def _execute(root: Path, site: Site, request: Run, provision_id: str | None) -> Site:
    domain = request.domain if request.action == "domain" else site.domain
    command = "create" if request.action == "provision" else request.action
    installation = {"id": site.id, "name": site.name, "template": site.template, "domain": domain}
    if provision_id:
        installation["provision_id"] = provision_id
    if command == "probe":
        fleet_probe.probe(site)
        site.busy = None
        site.message = "ready"
        return site
    if command == "restore_check":
        prepared = fleet_ops.prepare(root, installation)
        _restore(site, prepared.archive, prepared.sha256)
        command = "check"
    result = fleet_ops.execute(root, installation, command)
    return project(site, result, domain)


def project(site: Site, result: dict[str, Any], domain: str | None) -> Site:
    cert = result["certificate"]
    same = (
        domain == site.domain
        and site.cms_version == result.get("cms_version")
        and not result["restart_required"]
    )
    # Explicit projection. Never copy arbitrary runner output to the console.
    return Site(
        **site.model_dump(include={"id", "name", "template", "client_ids", "history"}),
        domain=domain,
        database=result.get("database", "unknown"),
        probe_status=site.probe_status if same else "unknown",
        probed_at=site.probed_at if same else None,
        reconciliation_required=site.reconciliation_required,
        reconciliation_revision=site.reconciliation_revision,
        recovery=site.recovery,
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
            code = failure(exc)
            if code == "submissions_changed":
                site.reconciliation_required = True
                site.reconciliation_revision += 1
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
            return _display(updated, _reserved(db, updated.id))


def failure(exc: Exception) -> str:
    code = str(exc) if isinstance(exc, fleet_ops.FleetError) else ""
    if code in {
        "invalid_site",
        "provision_failed",
        "not_installed",
        "backup_failed",
        "check_failed",
        "update_failed",
        "extension_incompatible",
        "domain_failed",
        "certificate_failed",
        "backup_invalid",
        "submissions_changed",
        "postgres_migration_required",
        "site_changed",
        "probe_failed",
        "probe_missing",
        "health_failed",
        "recovery_failed",
        "release_changed",
        "restart_required",
        "site_busy",
        "interrupted",
    }:
        return code
    if isinstance(exc, HTTPException) and exc.status_code == 409:
        return "site_busy"
    return "operation_failed"
