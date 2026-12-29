"""Run the Fleet stop-on-first-failure drill in ten disposable installations.

From the repository root: python tests/load/fleet_rollout.py
Needs the API dependencies, PostgreSQL 17 client and server tools on PATH.
"""

import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "core/api"), str(ROOT / "deploy/installers")]
from fleet_recovery import database  # noqa: E402

from app.schemas.fleet import NewSite, Run  # noqa: E402
from app.services import fleet  # noqa: E402
from app.services import fleet_ops as ops  # noqa: E402
from app.services import fleet_rollouts as queue  # noqa: E402

ACTOR = "lab"
IDS = [f"project-{i:02}" for i in range(1, 11)]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def prepare(work, stack):
    root = work / "agency"
    folder = work / "release"
    for name, src in ops._release("all", "default").items():
        dst = folder / ("examples/" + name if name.startswith("plugins/") else name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
    os.environ["FLEET_RELEASE_DIR"] = str(folder)
    package = folder / "package.json"
    manifest = ops._read(package)
    target = manifest["version"]
    ops._write(package, dict(manifest, version="1.4.0"))
    original = ops._site_env
    for index, slug in enumerate(IDS):
        use_pg = index % 2 == 1
        template = ("default", "studio", "studio", "default")[index % 4]
        if use_pg:
            cluster = work / slug
            cluster.mkdir()
            url = stack.enter_context(database(cluster, "postgresql"))
        else:
            url = "sqlite+aiosqlite:///../../data/site.db"

        def env(path, ports, url=url):
            return original(path, ports).replace("sqlite+aiosqlite:///../../data/site.db", url)

        with patch.object(ops, "_site_env", env):
            site = fleet.run(
                root,
                slug,
                ACTOR,
                Run(action="provision"),
                NewSite(id=slug, name=slug, template=template),
            )
            require(site.database == ("postgresql" if use_pg else "sqlite"), "Unknown database")
            require(site.cms_version == "1.4.0", "Incorrect initial release")
        (root / "sites" / slug / "content/uploads/lab.txt").write_text(slug, encoding="utf8")
        print(f"Provisioned {slug} {site.database} {template}", flush=True)
    ops._write(package, manifest)
    require(target != "1.4.0", "The target release must differ from the baseline")
    return root, folder, target


def fingerprint(root, slug):
    site = root / "sites" / slug
    digest = hashlib.sha256()
    for path in sorted(site.rglob("*")):
        digest.update(path.relative_to(site).as_posix().encode())
        if path.is_file():
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    digest.update((root / "private" / (slug + ".json")).read_bytes())
    url = make_url(dotenv_values(site / "core/api/.env", interpolate=False)["DATABASE_URL"])
    if url.get_backend_name() == "postgresql":
        data = subprocess.check_output(
            [
                "pg_dump",
                "-w",
                "-h",
                url.host,
                "-p",
                str(url.port),
                "-U",
                url.username,
                "-d",
                url.database,
                "--no-owner",
                "--no-acl",
            ],
            env=dict(ops._env(), PGPASSWORD=url.password),
            timeout=60,
        )
        # Newer pg_dump versions randomize the psql restricted-mode marker.
        digest.update(re.sub(rb"(?m)^\\(?:un)?restrict [^\n]+", b"", data))
    return digest.digest()


def attempt(root, ids):
    plan = queue.create(root, ids, ACTOR)
    queue.run(root, plan.id, plan.revision)
    result = queue.recent(root)[0]
    print(result.status, result.sites[0].error or result.sites[0].state, flush=True)
    require(all(item.state == "pending" for item in result.sites[1:]), "Later site attempted")
    return result


async def late_submission(site, insert):
    from datetime import UTC, datetime

    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db.form_models import Form, Lead

    # The URI belongs to the temporary project created above. It never comes from CLI input.
    engine = create_async_engine(
        dotenv_values(site / "core/api/.env", interpolate=False)["DATABASE_URL"]
    )
    try:
        async with engine.begin() as db:
            form = Form.__table__
            lead = Lead.__table__
            if insert:
                await db.execute(
                    form.insert().values(
                        id="drill",
                        slug="lab",
                        title={},
                        description={},
                        submit_label={},
                        fields=[],
                        channels=[],
                        published=True,
                    )
                )
                await db.execute(
                    lead.insert().values(
                        id="after-copy",
                        form_id="drill",
                        form_slug="lab",
                        form_title={},
                        form_version=1,
                        fields=[],
                        locale="en",
                        values={"lab": "retained"},
                        consent_at=datetime.now(UTC),
                        history=[],
                    )
                )
            data = await db.scalar(select(lead.c["values"]).where(lead.c.id == "after-copy"))
            require(data == {"lab": "retained"}, "Post-backup submission was lost")
    finally:
        await engine.dispose()


def exercise(work):
    with ExitStack() as stack:
        root, folder, target = prepare(work, stack)
        first, second = IDS[:2]
        # A new release file collides with an operator-owned, unmanaged site file.
        name = "core/api/app/lab_conflict.py"
        local = root / "sites" / first / name
        local.write_bytes(b"# local extension\n")
        (folder / name).write_bytes(b"# managed release\n")
        baseline = {slug: fingerprint(root, slug) for slug in IDS}
        result = attempt(root, IDS)
        require(result.sites[0].error == "update_failed", "Expected file conflict after recovery")
        require(local.read_bytes() == b"# local extension\n", "Overwrote local file")
        require(
            all(fingerprint(root, slug) == baseline[slug] for slug in IDS[1:]),
            "One of the other nine installations changed",
        )
        require(all(s.cms_version == "1.4.0" for s in fleet.projects(root)), "Unexpected upgrade")
        summary = {
            "sites": 10,
            "sqlite": 5,
            "postgresql": 5,
            "default": 5,
            "studio": 5,
            "first_error": result.sites[0].error,
            "unchanged_neighbors": 9,
        }
        original = ops.prepare

        def corrupt(root, installation):
            proof = original(root, installation)
            proof.archive.write_bytes(b"broken")
            return proof

        with patch.object(ops, "prepare", corrupt):
            result = attempt(root, IDS)
            require(
                result.sites[0].error in ("backup_invalid", "recovery_failed"),
                "Bad archive accepted",
            )
        summary["corrupt_backup_blocked"] = True
        require(
            all(fingerprint(root, slug) == baseline[slug] for slug in IDS[1:]),
            "Damaged archive affected a different installation",
        )
        # Move a PostgreSQL project to the front. The actual switch must now await a restart.
        result = attempt(root, IDS[1:] + [first])
        require(
            result.status == "restart" and result.sites[0].after == target,
            "Missing restart barrier",
        )
        require(
            all(fingerprint(root, slug) == baseline[slug] for slug in IDS[2:]),
            "A later site changed before restart",
        )
        # Accept a real submission during the restart window, then recheck its payload.
        pg_site = root / "sites" / second
        asyncio.run(late_submission(pg_site, True))
        pending = queue.decide(root, result.id, ACTOR, result.revision, False)
        queue.run(root, pending.id, pending.revision)
        attention = queue.recent(root)[0]
        require(
            attention.status == "reconcile" and attention.sites[0].error == "submissions_changed",
            "Missing reconciliation barrier",
        )
        require(
            all(item.state == "pending" for item in attention.sites[1:]),
            "Queue advanced after submission",
        )
        asyncio.run(late_submission(pg_site, False))
        summary["late_submission_retained"] = True
        reports = {s.id: s.recovery for s in fleet.projects(root)}
        for slug, kind in ((first, "sqlite"), (second, "postgresql")):
            require(reports[slug] is not None, "Missing recovery report")
            summary[kind + "_recovery"] = reports[slug].model_dump(mode="json")
        summary["target"] = target
        summary["restart_required"] = True
        return summary


def main():
    with tempfile.TemporaryDirectory(prefix="mdhaps-fleet-") as tmp, patch.dict(
        os.environ, ops._env(), clear=True
    ):
        work = Path(tmp).resolve()
        if os.name == "nt":
            user = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
            sid = re.search(rb"S-1-[0-9-]+", user).group().decode("ascii")
            subprocess.run(
                ["icacls", str(work), "/inheritance:r", "/grant:r", "*" + sid + ":(OI)(CI)F"],
                check=True,
                stdout=subprocess.DEVNULL,
            )
        print(json.dumps(exercise(work), indent=2))


if __name__ == "__main__":
    main()
