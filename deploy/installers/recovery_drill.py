"""Exercise SQLite recovery and rollback from a trusted earlier Git release."""

import argparse
import hashlib
import json
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

from local_source import copy_files, files, sync
from recovery_baseline import BASELINE_TAG, export_previous
from smoke_restore import revision, run, site_environment

ROOT = Path(__file__).resolve().parents[2]
PROBE = """
import io, sys
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app

with TestClient(app) as client:
    action = sys.argv[1]
    slugs = ["drill-first", "drill-last"]
    if action in {"seed", "publish"}:
        login = client.post("/api/auth/login", json={"email": "drill@example.test", "password": sys.argv[-1]})
        login.raise_for_status()
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        for slug in slugs if action == "seed" else ["drill-upgraded"]:
            post = client.post("/api/content/post", headers=headers, json={
                "slug": slug, "status": "published", "fields": {"title": slug, "body": "Body " + slug}
            })
            post.raise_for_status()
    if action == "seed":
        photo = io.BytesIO()
        Image.new("RGB", (380, 240), "blue").save(photo, "PNG")
        upload = client.post("/api/media/upload", headers=headers, files={
            "file": ("photo.png", photo.getvalue(), "image/png")
        })
        upload.raise_for_status()
        url = upload.json()["url"]
        assert client.get(url).content == photo.getvalue()
    else:
        url = sys.argv[2]
    if action == "publish":
        slugs.append("drill-upgraded")
    assert client.get("/api/health").json()["database"] == "healthy"
    for slug in slugs:
        post = client.get("/api/content/post/" + slug)
        post.raise_for_status()
        assert post.json()["fields"]["title"] == slug
    assert client.get(url).status_code == 200
    print("DRILL_URL=" + url)
"""


class StageFailure(Exception):
    pass


def command(site: Path, args: list[str], *, cwd: Path | None = None,
            inject: str | None = None, **variables: str) -> str:
    result = subprocess.run(
        args, check=False, cwd=cwd or site / "core/api", env={**site_environment(site), **variables},
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    output = result.stdout + result.stderr
    if inject and result.returncode and inject in output:
        raise StageFailure(inject)
    if result.returncode or inject:
        raise RuntimeError(f"Unexpected command result {result.returncode}: {output[-1600:]}")
    return result.stdout


def check_index(site: Path, schema: str) -> None:
    if schema in {"025", "026", "027", "028", "029", "030", "031", "032"}:
        with closing(sqlite3.connect(site / "site.db")) as db:
            indexes = {row[1] for row in db.execute("PRAGMA index_list('content')")}
        assert ("ix_content_editor_order" in indexes) == (schema != "025")


def inventory(site: Path) -> tuple[dict, dict]:
    with closing(sqlite3.connect(site / "site.db")) as db:
        rows = {slug: (content_id, fields, version, status, datetime.fromisoformat(updated))
                for slug, content_id, fields, version, status, updated
                in db.execute("SELECT slug, id, fields, version, status, updated_at FROM content")}
        if db.execute("SELECT version_num FROM alembic_version").fetchone()[0] in ("028", "029", "030", "031", "032"):
            imports = db.execute(
                "SELECT source_key, fingerprint, content_id FROM imported_sources"
            ).fetchall()
            if imports:
                assert imports == [("a" * 64, "b" * 64, rows["drill-first"][0])]
                # Keep the timestamp last for recovery point comparisons.
                row = rows["drill-first"]
                rows["drill-first"] = (*row[:-1], tuple(imports), row[-1])
        media = db.execute("SELECT url, storage_path FROM media").fetchall()
        assert len(media) == 1
        for url, path in media:
            assert Path(path) == site / url.lstrip("/") and Path(path).is_file()
    digests = {}
    for name in ("config", "plugins", "uploads"):
        for path in (site / name).rglob("*"):
            if path.is_file() and not path.name.startswith(".last-"):
                digests[path.relative_to(site).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return rows, digests


def check_data(site: Path, expected: tuple[dict, dict], schema: str, *, upgraded: bool = False) -> dict:
    assert revision(site) == schema
    check_index(site, schema)
    rows, digests = inventory(site)
    if upgraded:
        assert rows.pop("drill-upgraded")[3] == "published"
    assert expected[1] == digests, "Recovered files differ"
    lost = sum(rows.get(slug) != record for slug, record in expected[0].items())
    last = max(row[-1] for row in expected[0].values())
    recovered = max((row[-1] for row in rows.values()), default=None)
    gap = (last - recovered).total_seconds() if recovered else None
    if lost or rows != expected[0]:
        raise RuntimeError(f"Recovered content differs: {lost} missing or changed records, RPO gap {gap}s")
    return {"lost_records": lost, "rpo_gap_seconds": gap}


def build(site: Path, node_cli: Path | None, fail: bool) -> None:
    if node_cli:
        host = site / "core/plugin-host"
        if fail:
            with (host / "src/index.ts").open("a", encoding="utf-8") as entry:
                entry.write("\nconst DRILL_BUILD = ;\n")
        # Node's ESM resolver ignores NODE_PATH. Use a temporary link so tsup
        # loads the release's own configuration with the installed dependencies.
        link = host / "node_modules"
        modules = ROOT / "core/plugin-host/node_modules"
        command(site, ["node", "-e",
                       "require('fs').symlinkSync(process.argv[1], 'node_modules', 'junction')",
                       str(modules)], cwd=host)
        try:
            command(site, ["node", str(node_cli)], cwd=host, inject="DRILL_BUILD" if fail else None)
        finally:
            if link.resolve() != modules.resolve():
                raise RuntimeError("Unexpected dependencies link")
            if link.is_symlink():
                link.unlink()
            else:
                link.rmdir()  # Windows junction only, never recurse
        assert (host / "dist/index.js").is_file()
        assert (host / "dist/python_worker.py").is_file()
    else:
        if fail:
            (site / "core/api/app/DRILL_BUILD.py").write_text("invalid =\n", encoding="utf-8")
        command(site, [sys.executable, "-m", "compileall", "-q", "app"], inject="DRILL_BUILD" if fail else None)


def upgrade(site: Path, current: Path, fault: str | None, node_cli: Path | None, url: str, password: str):
    sync(site, current)
    if fault == "migration":
        head = run(site, "-m", "alembic", "heads").split()[0]
        (site / "core/api/alembic/versions/drill.py").write_text(
            f'revision = "drill"\ndown_revision = {head!r}\n'
            'def upgrade():\n    raise RuntimeError("DRILL_MIGRATION")\n', encoding="utf-8"
        )
    command(site, [sys.executable, "app/db/init_db.py"],
            inject="DRILL_MIGRATION" if fault == "migration" else None)
    build(site, node_cli, fault == "build")
    if fault == "startup":
        with (site / "core/api/app/main.py").open("a", encoding="utf-8") as app:
            app.write('\n@asynccontextmanager\nasync def fail_startup(app):\n'
                      '    raise RuntimeError("DRILL_STARTUP")\n    yield\n'
                      'app.router.lifespan_context = fail_startup\n')
    command(site, [sys.executable, "-c", PROBE, "publish", url, password],
            inject="DRILL_STARTUP" if fault == "startup" else None)


def exercise(temp: Path, ref: str | None, require_node_build: bool, target: str | None = None) -> dict:
    node = ROOT / "core/plugin-host/node_modules/tsup/dist/cli-default.js"
    node_cli = node if node.exists() and shutil.which("node") else None
    if require_node_build and not node_cli:
        raise RuntimeError("Install the workspace dependencies and Node.js to build plugin-host")
    old = temp / "old-release"
    commit = export_previous(old, ref)
    current, live = temp / "current", temp / "live"
    if target:
        if export_previous(current, target) == commit:
            raise ValueError("Select two different releases")
    else:
        copy_files(files(ROOT), current)
    live.mkdir()
    sync(live, old, initial=True)
    store, key = temp / "external", temp / "key.bin"
    store.mkdir()
    (store / ".mdhaps-offsite").touch()
    script = str(current / "core/api/scripts/backup.py")
    run(live, script, "keygen", str(key))
    env = live / "core/api/.env"
    env.write_text(f"MDHAPS_OFFSITE_DIR={store}\nMDHAPS_BACKUP_KEY_FILE={key}\n"
                   f"DRILL_SECRET={secrets.token_hex(24)}\n", encoding="utf-8")
    password = secrets.token_hex(24)
    run(live, "app/db/init_db.py", "--admin-email", "drill@example.test", "--admin-password", password)
    (live / "config").mkdir(exist_ok=True)
    (live / "config/site-settings.json").write_text('{"siteName":"Recovery"}', encoding="utf-8")
    shutil.copytree(live / "examples/plugins/reading-time", live / "plugins/reading-time")
    (live / "plugins/approved.json").write_text('[{"slug":"reading-time","version":"1.0.0"}]', encoding="utf-8")
    output = run(live, "-c", PROBE, "seed", password)
    url = next(line.removeprefix("DRILL_URL=") for line in output.splitlines() if line.startswith("DRILL_URL="))
    # All writer processes have exited. No candidate shares a directory or a DB with live.
    before = revision(live)
    if (ref or BASELINE_TAG) == BASELINE_TAG:
        assert before == "026"
    elif ref in ("v1.2.0", "v1.3.0", "v1.3.1"):
        assert before == "028"
    if before == "028":
        with closing(sqlite3.connect(live / "site.db")) as db:
            db.execute(
                "INSERT INTO imported_sources(source_key,fingerprint,content_id,created_at) "
                "SELECT ?, ?, id, CURRENT_TIMESTAMP FROM content WHERE slug='drill-first'",
                ("a" * 64, "b" * 64),
            )
            db.commit()
    check_index(live, before)
    expected = inventory(live)
    assert len(expected[0]) == 2
    run(live, script, "--site-dir", str(live), "create", "--label", "before-update")
    archive = next(store.glob("*before-update.tar.gz.enc"))
    marker = json.loads((live / "config/.last-offsite-backup.json").read_text())
    assert marker["revision"] == before and marker["filename"] == archive.name
    print(f"Frozen source {commit[:12]}, schema {before}, verified encrypted copy", flush=True)
    report = {"from_commit": commit, "from_revision": before, "from_api_sha256": marker["api_sha256"],
              "baseline": "release", "from_ref": ref or BASELINE_TAG,
              "build": "plugin-host" if node_cli else "compileall", "rollback": {}}
    for fault in ("migration", "build", "startup", None):
        started = time.monotonic()
        site = temp / (fault or "clean")
        site.mkdir()
        sync(site, old, initial=True)
        args = [sys.executable, script, "--site-dir", str(site)]
        checks = [str(archive), "--match-release", "--expected-revision", before]
        variables = {"MDHAPS_BACKUP_KEY_FILE": str(key)}
        if not fault:
            recovered_env = temp / "recovered.env"
            command(site, [*args, "verify", *checks, "--extract-env", str(recovered_env)], **variables)
            assert recovered_env.read_bytes() == env.read_bytes()
        command(site, [*args, "restore", *checks, "--yes"], **variables)
        check_data(site, expected, before)
        if not fault:
            run(site, "-c", PROBE, "read", url)
            report["restore_seconds"] = round(time.monotonic() - started, 3)
        try:
            upgrade(site, current, fault, node_cli, url, password)
        except StageFailure:
            assert fault
            incident = time.monotonic()
            run(live, "-c", PROBE, "read", url)
            result = check_data(live, expected, before)
            report["rollback"][fault] = {
                "rto_seconds": round(time.monotonic() - incident, 3),
                "exercise_seconds": round(time.monotonic() - started, 3),
                **result,
            }
            print(f"Recovered after {fault}: {report['rollback'][fault]}", flush=True)
            continue
        if fault:
            raise RuntimeError(f"Failed to trigger {fault}")
        after = revision(site)
        if before == "026":
            assert before != after
        if target == "v1.3.0":
            assert after == "028"
        heads = run(site, "-m", "alembic", "heads").splitlines()
        assert [line.split()[0] for line in heads if line.strip()] == [after]
        report["to_revision"] = after
        report["to_ref"] = target or "working-tree"
        report.update(check_data(site, expected, after, upgraded=True))
        report["restore_and_upgrade_seconds"] = round(time.monotonic() - started, 3)
        run(site, "-m", "alembic", "check")
        run(site, "scripts/backup.py", "create", "--label", "after-update")
        snapshot = next((site / "backups").glob("*after-update.tar.gz"))
        new = json.loads(run(site, "scripts/backup.py", "verify", str(snapshot),
                             "--match-release", "--expected-revision", after))
        assert new["api_sha256"] != marker["api_sha256"]
        report["to_api_sha256"] = new["api_sha256"]
    # Successful candidate publications must not leak into the rolled-back release.
    run(live, "-c", PROBE, "read", url)
    check_data(live, expected, before)
    return report


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-ref", help=f"Trusted Git tag or commit from an earlier release (default: {BASELINE_TAG})")
    parser.add_argument("--to-ref", help="Trusted target release (default: working tree)")
    parser.add_argument("--require-node-build", action="store_true")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="mdhaps-drill-") as root:
        print(json.dumps(exercise(Path(root).resolve(), options.from_ref, options.require_node_build, options.to_ref),
                         indent=2, sort_keys=True))
