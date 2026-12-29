"""Durable, fail-closed CMS rollouts for one agency registry."""

import hashlib
import json
import shutil
import sqlite3
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from app.schemas.fleet import Rollout, RolloutItem, Site
from app.services import fleet, fleet_probe, fleet_storage
from app.services import fleet_ops as ops

BOUNDARIES = (1, 4, 10)


def _digest(files: dict[str, Path]) -> str:
    rows = [
        (name, hashlib.sha256(path.read_bytes()).hexdigest())
        for name, path in sorted(files.items())
    ]
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def _release() -> dict[str, Path]:
    # CMS updates include both workspace manifests, regardless of active theme.
    return ops._release("cms", "default")


def _stage(folder: Path, expected: str) -> tuple[dict[str, Path], str]:
    files = {}
    for name, src in _release().items():
        dst = folder / name
        if not dst.resolve().is_relative_to(folder) or ".." in Path(name).parts:
            raise ops.FleetError("release_changed")
        dst.parent.mkdir(exist_ok=True, parents=True)
        files[name] = shutil.copyfile(src, dst)
    if _digest(files) != expected:
        raise ops.FleetError("release_changed")
    version = ops._read(files["package.json"])["version"]
    if not isinstance(version, str) or not version:
        raise ops.FleetError("release_changed")
    return files, version


def _save(db: sqlite3.Connection, plan: Rollout, *, claimed: bool = True) -> None:
    plan.updated_at = datetime.now(UTC)
    plan.revision += 1
    active = 1 if plan.status in ("running", "restart", "waiting") else None
    if not active:
        db.execute("DELETE FROM restart_checks WHERE rollout_id=?", (plan.id,))
    db.execute(
        "UPDATE rollouts SET data=?,active=?,claimed=? WHERE id=?",
        (plan.model_dump_json(), active, int(claimed), plan.id),
    )


def _next(plan: Rollout) -> RolloutItem:
    return next(item for item in plan.sites if item.state != "updated")


def _failed(plan: Rollout, item: RolloutItem, code: str) -> None:
    plan.status = "reconcile" if code == "submissions_changed" else "failed"
    item.state = "reconcile" if code == "submissions_changed" else "failed"
    item.error = code


def _recover(db: sqlite3.Connection, root: Path, plan: Rollout, claimed: int) -> None:
    if plan.status != "running":
        return
    # Allow time for the HTTP response to flush and the queued task to take the OS lock.
    if not claimed and datetime.now(UTC) - plan.updated_at < timedelta(minutes=2):
        return
    try:
        with fleet._lock(root, "rollout"):
            item = _next(plan)
            _failed(plan, item, "interrupted")
            _save(db, plan)
            fleet._recover(db, root, fleet._load(db, item.id))
    except HTTPException as exc:
        if exc.status_code != 409:
            raise


def recent(root: Path) -> list[Rollout]:
    with fleet._registry(root) as db:
        rows = db.execute(
            "SELECT data, claimed FROM rollouts ORDER BY rowid DESC LIMIT 20"
        ).fetchall()
        result = []
        for data, claimed in rows:
            plan = Rollout.model_validate_json(data)
            _recover(db, root, plan, claimed)
            result.append(plan)
        return result


def create(root: Path, ids: list[str], actor: str) -> Rollout:
    try:
        digest = _digest(_release())
    except Exception:
        raise fleet.issue(409, "release_changed") from None
    with fleet._registry(root) as db:
        row = db.execute("SELECT data,claimed FROM rollouts WHERE active=1").fetchone()
        if row:
            previous = Rollout.model_validate_json(row[0])
            _recover(db, root, previous, row[1])
            if previous.status in ("running", "restart", "waiting"):
                raise fleet.issue(409, "rollout_busy")
        # A finished worker can still be cleaning up its private staging directory.
        # Reject a new start until the previous OS lease has actually been released.
        with fleet._lock(root, "rollout"):
            pass
        entries = []
        for slug in ids:
            site = fleet._load(db, slug)
            fleet._recover(db, root, site)
            if not site.provisioned:
                raise fleet.issue(409, "not_installed")
            if site.busy:
                raise fleet.issue(409, "site_busy")
            if site.restart_required:
                raise fleet.issue(409, "restart_required")
            if site.reconciliation_required:
                raise fleet.issue(409, "submissions_changed")
            if site.domain and not fleet_probe.runner():
                raise fleet.issue(409, "probe_missing")
            entries.append(RolloutItem(id=slug, before=site.cms_version))
        now = datetime.now(UTC)
        plan = Rollout(id=uuid4().hex, sites=entries, created_at=now, updated_at=now)
        db.execute(
            "INSERT INTO rollouts VALUES(?,1,?,?,?,0)",
            (plan.id, plan.model_dump_json(), actor, digest),
        )
        return plan


def decide(root: Path, key: str, actor: str, revision: int, cancel: bool) -> Rollout:
    with fleet._lock(root, "rollout"), fleet._registry(root) as db:
        row = db.execute("SELECT data FROM rollouts WHERE id=? AND active=1", (key,)).fetchone()
        if not row:
            raise fleet.issue(409, "stale_revision")
        plan = Rollout.model_validate_json(row[0])
        if plan.revision != revision or plan.status not in ("restart", "waiting"):
            raise fleet.issue(409, "stale_revision")
        if cancel:
            plan.status = "cancelled"
        else:
            if plan.status == "waiting":
                plan.wave += 1
            plan.status = "running"
        db.execute("UPDATE rollouts SET actor=? WHERE id=?", (actor, key))
        _save(db, plan, claimed=False)
        return plan


def _check(site: Site, result: dict[str, Any], version: str) -> None:
    if site.restart_required:
        raise ops.FleetError("restart_required")
    if (
        site.status != "ready"
        or site.cms_version != version
        or result.get("runtime_version") != version
    ):
        raise ops.FleetError("health_failed")
    if site.domain:
        if site.certificate_status != "valid":
            raise ops.FleetError("certificate_failed")
        fleet_probe.probe(site)


def _submissions(root: Path, slug: str) -> str:
    storage = fleet_storage.inspect(ops._path(root.resolve(), slug))
    return fleet_storage.submissions(storage)


def _step(
    root: Path, plan: Rollout, item: RolloutItem, actor: str, release: dict[str, Path], version: str
) -> None:
    # Only lock and touch the site at the head of the queue. No speculative backups.
    with fleet._lock(root, "site-" + item.id):
        with fleet._registry(root) as db:
            site = fleet._load(db, item.id)
            if site.busy:
                raise ops.FleetError("site_busy")
            installation = site.model_dump(include={"id", "template", "domain", "name"})
            install = item.state == "pending"
            receipt = db.execute(
                "SELECT submissions FROM restart_checks WHERE rollout_id=? AND site_id=?",
                (plan.id, item.id),
            ).fetchone()
            site.busy = "update_cms" if install else "check"
            item.state = "running"
            fleet._store(db, site)
            _save(db, plan)
        try:
            if install:
                current = ops.execute(root, installation, "check")
                if current.get("cms_version") != item.before or current["restart_required"]:
                    raise ops.FleetError("site_changed")
                if site.domain:
                    site = fleet.project(site, current, site.domain)
                    site.busy = "update_cms"
                    if site.cms_version is None:
                        raise ops.FleetError("health_failed")
                    _check(site, current, site.cms_version)
                if site.reconciliation_required:
                    raise ops.FleetError("submissions_changed")
                prepared = ops.prepare(root, installation)
                baseline = prepared.submissions
                fleet._restore(site, prepared.archive, prepared.sha256)
                ops.verify(root, installation, prepared)
                result = ops.execute(
                    root, installation, "update_cms", prepared=prepared, release=release
                )
            else:
                if not receipt:
                    raise ops.FleetError("interrupted")
                baseline = receipt[0]
                result = ops.execute(root, installation, "check")
            site = fleet.project(site, result, site.domain)
            item.after = site.cms_version
            if site.cms_version != version:
                raise ops.FleetError("update_failed")
            if _submissions(root, item.id) != baseline:
                raise ops.FleetError("submissions_changed")
            if site.restart_required:
                item.state = plan.status = "restart"
            else:
                _check(site, result, version)
                item.state = "updated"
                done = sum(row.state == "updated" for row in plan.sites)
                if done == len(plan.sites):
                    plan.status = "completed"
                elif done == BOUNDARIES[plan.wave - 1]:
                    plan.status = "waiting"
        except Exception as exc:
            code = fleet.failure(exc)
            _failed(plan, item, code)
            site.message = code
            if code == "submissions_changed":
                site.reconciliation_required = True
                site.reconciliation_revision += 1
        site.busy = None
        fleet._record(
            site,
            actor,
            "update_cms" if install else "check",
            item.error is None,
            item.error or site.message,
        )
        with fleet._registry(root) as db:
            fleet._store(db, site)
            if plan.status == "restart":
                db.execute(
                    "INSERT OR REPLACE INTO restart_checks VALUES (?,?,?)",
                    (plan.id, item.id, baseline),
                )
            else:
                db.execute("DELETE FROM restart_checks WHERE rollout_id=?", (plan.id,))
            _save(db, plan)


def _check_previous(root: Path, plan: Rollout, actor: str, version: str) -> None:
    # A healthy canary may have failed while the operator was reviewing a wave.
    for item in plan.sites:
        if item.state != "updated":
            break
        try:
            with fleet._lock(root, "site-" + item.id):
                with fleet._registry(root) as db:
                    site = fleet._load(db, item.id)
                data = site.model_dump(include={"id", "name", "domain", "template"})
                result = ops.execute(root, data, "check")
                site = fleet.project(site, result, site.domain)
                try:
                    _check(site, result, version)
                except Exception as exc:
                    site.message = fleet.failure(exc)
                    fleet._record(site, actor, "check", False, site.message)
                    raise
                finally:
                    with fleet._registry(root) as db:
                        fleet._store(db, site)
        except Exception as exc:
            _failed(plan, item, fleet.failure(exc))
            with fleet._registry(root) as db:
                _save(db, plan)
            return


def run(root: Path, key: str, revision: int) -> None:
    # A worker lost before the next commit is never automatically restarted.
    with fleet._lock(root, "rollout"):
        with fleet._registry(root) as db:
            row = db.execute(
                "SELECT data,actor,digest FROM rollouts WHERE id=? AND active=1 AND claimed=0",
                (key,),
            ).fetchone()
            if not row:
                return
            plan = Rollout.model_validate_json(row[0])
            if plan.status != "running" or plan.revision != revision:
                return
            _save(db, plan)
        try:
            with tempfile.TemporaryDirectory(prefix=".rollout-", dir=root) as folder:
                files, version = _stage(Path(folder), row[2])
                _check_previous(root, plan, row[1], version)
                while plan.status == "running":
                    _step(root, plan, _next(plan), row[1], files, version)
        except Exception as exc:
            with fleet._registry(root) as db:
                res = db.execute(
                    "SELECT data FROM rollouts WHERE id=? AND active=1", (key,)
                ).fetchone()
                if res:
                    pending = Rollout.model_validate_json(res[0])
                    if pending.status == "running":
                        _failed(pending, _next(pending), fleet.failure(exc))
                        _save(db, pending)
