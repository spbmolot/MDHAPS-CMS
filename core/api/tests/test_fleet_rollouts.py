"""Public API, restart barriers and failure containment for the agency console."""

import json
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.schemas.fleet import NewSite, Run
from app.services import fleet, fleet_probe, fleet_recovery
from app.services import fleet_ops as ops
from app.services import fleet_rollouts as queue
from tests.test_fleet import BASE, SITES, account, agency, snapshot  # noqa: F401

GROUP = BASE + "/rollouts"
IDS = [f"site-{i}" for i in range(10)]


def receipt(*args, **kwargs):
    return {
        "checked_at": datetime.now(UTC),
        "duration_ms": 6000,
        "rpo_seconds": 12,
        "mode": "isolated",
        "checks": list(fleet_recovery.CHECKS),
    }


@pytest.fixture
def sites(agency, monkeypatch, tmp_path):  # noqa: F811
    client, admin = agency
    root = get_settings().fleet_dir
    versions = dict.fromkeys(IDS, "1.0.0")
    restart = set()
    bad = set()
    applied = []
    prepared = []
    release = tmp_path / "package.json"
    release.write_text('{"version":"1.5.0"}', encoding="utf8")
    monkeypatch.setattr(queue, "_release", lambda: {"package.json": release})

    def execute(root, site, action, *, prepared=None, release=None):
        slug = site["id"]
        if action == "update_cms":
            assert prepared.sha256 == slug and release
            applied.append(slug)
            versions[slug] = "1.5.0"
        return {
            **snapshot(root, site, action),
            "cms_version": versions[slug],
            "runtime_version": "old" if slug in bad else versions[slug],
            "restart_required": slug in restart and slug in applied,
            "database": "postgresql" if IDS.index(slug) % 2 else "sqlite",
        }

    def prepare(root, site):
        prepared.append(site["id"])
        return SimpleNamespace(archive=Path("test"), sha256=site["id"], submissions=site["id"])

    monkeypatch.setattr(queue, "_submissions", lambda root, slug: slug)
    monkeypatch.setattr(ops, "execute", execute)
    monkeypatch.setattr(ops, "prepare", prepare)
    monkeypatch.setattr(ops, "verify", lambda *args: None)
    monkeypatch.setattr(fleet_recovery, "verify", receipt)
    for slug in IDS:
        fleet.run(
            root,
            slug,
            "agent",
            Run(action="provision"),
            NewSite(id=slug, name=slug, template="default"),
        )
    return SimpleNamespace(
        root=root,
        client=client,
        admin=admin,
        applied=applied,
        prepared=prepared,
        bad=bad,
        restart=restart,
        release=release,
    )


def latest(s):
    return s.client.get(GROUP, headers=s.admin).json()[0]


def start(s, ids=IDS):
    response = s.client.post(GROUP, headers=s.admin, json={"site_ids": ids, "confirm": True})
    assert response.status_code == 202, response.text
    return latest(s)


def action(s, plan, operation="advance", expected=202):
    response = s.client.post(
        f"{GROUP}/{plan['id']}/{operation}",
        headers=s.admin,
        json={"revision": plan["revision"], "confirm": True},
    )
    assert response.status_code == expected, response.text
    return latest(s)


def test_waves_stop_for_review_and_reject_stale_confirmations(sites):
    s = sites
    order = IDS[::-1]
    first = start(s, order)
    assert s.applied == order[:1] and first["status"] == "waiting" and first["wave"] == 1
    assert (
        s.client.post(GROUP, headers=s.admin, json={"site_ids": order, "confirm": True}).status_code
        == 409
    )
    assert all(site.operations == ["check"] for site in fleet.projects(s.root))
    assert (
        s.client.post(
            SITES + "/site-1/actions", headers=s.admin, json={"action": "backup"}
        ).status_code
        == 409
    )
    second = action(s, first)
    assert s.applied == order[:4] and second["status"] == "waiting" and second["wave"] == 2
    action(s, first, expected=409)
    third = action(s, second)
    assert (
        s.applied == s.prepared == order and third["status"] == "completed" and third["wave"] == 3
    )
    assert all(row["state"] == "updated" for row in third["sites"])
    assert all(
        site.recovery.duration_ms == 6000 and site.recovery.rpo_seconds == 12
        for site in fleet.projects(s.root)
    )


@pytest.mark.parametrize(
    "reason", ["backup_invalid", "update_failed", "recovery_failed", "submissions_changed"]
)
def test_first_failure_leaves_nine_untouched(sites, monkeypatch, reason):
    s = sites
    before = fleet.projects(s.root)

    def fail(*args, **kwargs):
        raise ops.FleetError(reason)

    if reason == "recovery_failed":
        monkeypatch.setattr(fleet_recovery, "verify", fail)
    elif reason == "update_failed":
        real = ops.execute

        def execute(root, site, action, **kwargs):
            if action == "update_cms":
                fail()
            return real(root, site, action, **kwargs)

        monkeypatch.setattr(ops, "execute", execute)
    else:
        monkeypatch.setattr(ops, "verify", fail)
    plan = start(s)
    assert not s.applied and s.prepared == IDS[:1]
    assert plan["sites"][0]["error"] == reason
    assert all(i["state"] == "pending" for i in plan["sites"][1:])
    assert fleet.projects(s.root)[1:] == before[1:]
    action(s, plan, expected=409)
    if reason == "submissions_changed":
        assert plan["status"] == "reconcile"
        site = fleet.projects(s.root)[0]
        assert site.reconciliation_required and "update_cms" not in site.operations
        assert (
            s.client.post(
                GROUP, headers=s.admin, json={"site_ids": IDS, "confirm": True}
            ).status_code
            == 409
        )
        path = SITES + "/site-0"
        assert (
            s.client.post(
                path + "/actions", headers=s.admin, json={"action": "update_cms"}
            ).status_code
            == 409
        )
        body = {"confirm": True, "revision": site.reconciliation_revision}
        assert (
            s.client.post(
                path + "/reconcile", headers=s.admin, json={**body, "confirm": False}
            ).status_code
            == 422
        )
        repaired = s.client.post(path + "/reconcile", headers=s.admin, json=body)
        assert repaired.status_code == 200 and not repaired.json()["reconciliation_required"]
        assert s.client.post(path + "/reconcile", headers=s.admin, json=body).status_code == 409
    else:
        assert plan["status"] == "failed"


def test_second_wave_fails_on_third_site(sites, monkeypatch):
    s = sites
    first = start(s)

    def changed(root, site, prepared):
        if site["id"] == IDS[2]:
            raise RuntimeError("secret password hidden")

    monkeypatch.setattr(ops, "verify", changed)
    result = action(s, first)
    assert result["status"] == "failed" and result["sites"][2]["error"] == "operation_failed"
    assert s.prepared == IDS[:3] and s.applied == IDS[:2]
    assert "secret password" not in str(result)


def test_restart_waits_for_runtime_and_checks_canary_again(sites):
    s = sites
    s.restart.add(IDS[0])
    plan = start(s)
    assert plan["status"] == "restart" and s.applied == IDS[:1]
    plan = action(s, plan)
    assert plan["status"] == "restart" and s.applied == IDS[:1]
    s.restart.clear()
    plan = action(s, plan)
    assert plan["status"] == "waiting" and s.applied == IDS[:1]
    s.bad.add(IDS[0])
    failure = action(s, plan)
    assert failure["status"] == "failed" and failure["sites"][0]["error"] == "health_failed"
    assert s.applied == IDS[:1]


def test_cancel_does_not_restore_old_database_and_release_is_pinned(sites):
    s = sites
    first = start(s)
    stopped = action(s, first, "cancel", 200)
    assert stopped["status"] == "cancelled" and s.applied == IDS[:1]
    assert fleet.projects(s.root)[0].cms_version == "1.5.0"
    first = start(s, IDS[1:])
    s.release.write_text('{"version":"newer"}', encoding="utf8")
    result = action(s, first)
    assert result["sites"][1]["error"] == "release_changed" and s.prepared == IDS[:2]


def test_interrupted_worker_cannot_resume_new_revision(sites):
    s = sites
    plan = queue.create(s.root, IDS, "operator")
    with fleet._registry(s.root) as db:
        queue._save(db, plan)
    with fleet._lock(s.root, "rollout"):
        assert latest(s)["status"] == "running"
    assert latest(s)["sites"][0]["error"] == "interrupted"
    queue.run(s.root, plan.id, plan.revision)
    assert not s.prepared
    assert start(s, [IDS[1]])["status"] == "completed"


def test_client_visibility_validation_and_actions(sites):
    s = sites
    for ids in ([], IDS + ["extra"], ["a", "a"], ["../a"]):
        assert (
            s.client.post(
                GROUP, headers=s.admin, json={"site_ids": ids, "confirm": True}
            ).status_code
            == 422
        )
    for confirm in (False, "true", 1):
        assert (
            s.client.post(
                GROUP, headers=s.admin, json={"site_ids": IDS, "confirm": confirm}
            ).status_code
            == 422
        )
    key, auth = account(s.client, s.admin, "guest")
    fleet.set_access(s.root, "site-0", [key], "agent")
    response = s.client.post(
        SITES + "/site-0/actions", headers=s.admin, json={"action": "restore_check"}
    )
    assert response.json()["recovery"]["checks"] == list(fleet_recovery.CHECKS)
    first = start(s)
    body = {"revision": first["revision"], "confirm": True}
    assert s.client.get(GROUP, headers=auth).status_code == 403
    for path, data in (
        (GROUP, {"site_ids": IDS, "confirm": True}),
        (GROUP + "/" + first["id"] + "/cancel", body),
        (GROUP + "/" + first["id"] + "/advance", body),
        (SITES + "/site-0/actions", {"action": "restore_check"}),
        (SITES + "/site-0/reconcile", body),
    ):
        assert s.client.post(path, headers=auth, json=data).status_code == 403
    visible = s.client.get(BASE, headers=auth).json()["sites"]
    assert len(visible) == 1 and visible[0]["id"] == "site-0"
    assert not visible[0]["operations"] and visible[0]["recovery"] is None
    assert "site-1" not in str(visible) and "not-in-response" not in str(visible)


def test_external_probe_bound_to_domain_nonce_and_version(sites, monkeypatch):
    site = fleet.projects(sites.root)[0]
    site.domain = "approved.example.org"
    monkeypatch.setattr(fleet_probe, "runner", lambda: Path("/observer"))

    def check(command, **options):
        data = json.loads(options["input"])
        assert set(data) == {"version", "domain", "nonce"}
        assert data["domain"] == site.domain
        return SimpleNamespace(stdout=json.dumps({**data, "status": "ready"}).encode())

    monkeypatch.setattr(fleet_probe.subprocess, "run", check)
    fleet_probe.probe(site)
    assert site.probe_status == "ready"
    site.probed_at -= timedelta(minutes=16)
    fleet_probe.age(site)
    assert site.probe_status == "stale"
    monkeypatch.setattr(
        fleet_probe.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=b'{"status":"ready"}')
    )
    with pytest.raises(ops.FleetError, match="probe_failed"):
        fleet_probe.probe(site)
    assert site.probe_status == "failed"


def test_submission_while_waiting_for_restart(sites, monkeypatch):
    s = sites
    s.restart.add(IDS[0])
    first = start(s)
    assert first["status"] == "restart"
    s.restart.clear()
    monkeypatch.setattr(queue, "_submissions", lambda *args: "changed")
    result = action(s, first)
    assert result["status"] == "reconcile" and s.applied == IDS[:1]
    assert fleet.projects(s.root)[0].reconciliation_required


def test_advance_during_worker_cleanup_does_not_consume_revision(sites):
    s = sites
    plan = start(s)
    with fleet._lock(s.root, "rollout"):
        blocked = action(s, plan, expected=409)
    assert blocked == plan
    assert action(s, plan)["status"] == "waiting"
    assert s.applied == IDS[:4]


def test_observer_rejects_unapproved_domains_and_wrong_version(monkeypatch):
    observer = runpy.run_path(str(ops.SOURCE / "deploy/installers/fleet_probe.py"))["check"]
    request = {"domain": "example.org", "nonce": "f" * 48, "version": "1.5.0"}
    calls = []

    def reply(remote, path, *args, **kwargs):
        calls.append((remote.host, path))
        if path == "/":
            return b"<html>OK</html>", {}
        return b'{"status":"ready","version":"1.5.0"}', {}

    monkeypatch.setattr(observer.__globals__["Remote"], "_request", reply)
    with pytest.raises(ValueError):
        observer(request, ["other.example.org"])
    assert not calls
    with pytest.raises(ValueError):
        observer({**request, "version": "wrong"}, ["example.org"])
    assert observer(request, ["example.org"]) == {**request, "status": "ready"}
    assert calls == [("example.org", "/api/health/ready")] * 2 + [("example.org", "/")]


def test_public_sites_require_observer_and_current_fresh_version(sites, monkeypatch):
    s = sites
    with fleet._registry(s.root) as db:
        site = fleet._load(db, IDS[0])
        site.domain = "public.example.org"
        fleet._store(db, site)
    monkeypatch.setattr(fleet_probe, "runner", lambda: None)
    rejected = s.client.post(GROUP, headers=s.admin, json={"site_ids": IDS, "confirm": True})
    assert rejected.status_code == 409 and rejected.json()["detail"]["code"] == "probe_missing"
    assert not s.prepared
    monkeypatch.setattr(fleet_probe, "runner", lambda: Path("/observer"))
    original = ops.execute

    def valid(root, site, action, **options):
        return {**original(root, site, action, **options), "certificate": {"status": "valid"}}

    monkeypatch.setattr(ops, "execute", valid)
    seen = []

    def observer(command, **params):
        data = json.loads(params["input"])
        seen.append(data["version"])
        return SimpleNamespace(
            stdout=json.dumps({**data, "version": "1.0.0", "status": "ready"}).encode()
        )

    monkeypatch.setattr(fleet_probe.subprocess, "run", observer)
    plan = start(s)
    assert plan["status"] == "failed" and plan["sites"][0]["error"] == "probe_failed"
    assert seen == ["1.0.0", "1.5.0"]
    assert s.applied == s.prepared == IDS[:1]
    assert fleet.projects(s.root)[0].probe_status == "failed"


def test_second_wave_new_submission_requires_one_explicit_reconciliation(sites, monkeypatch):
    s = sites
    first = start(s)

    def verify(root, site, prepared):
        if site["id"] == IDS[2]:
            raise ops.FleetError("submissions_changed")

    monkeypatch.setattr(ops, "verify", verify)
    result = action(s, first)
    assert result["status"] == "reconcile" and s.applied == IDS[:2]
    assert [item["state"] for item in result["sites"]] == ["updated", "updated", "reconcile"] + [
        "pending"
    ] * 7
    refreshed = fleet.run(s.root, IDS[2], "operator", Run(action="check"))
    assert refreshed.reconciliation_required and refreshed.reconciliation_revision == 1
    assert [site.id for site in fleet.projects(s.root) if site.reconciliation_required] == IDS[2:3]
