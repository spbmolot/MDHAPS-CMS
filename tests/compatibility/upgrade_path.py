"""Rehearse release migrations and backup rollback in private disposable databases.

Examples from the repository root with Python 3.12 and the API dependencies:

    python tests/compatibility/upgrade_path.py --latest-1x /tmp/release-1.x --engine sqlite
    python tests/compatibility/upgrade_path.py --latest-ref v1.9.1 --candidate /tmp/rc \
        --engine both --require-2 --report upgrade.json

Only supply trusted code. No DSNs, existing installations or populated databases are
accepted as targets. PostgreSQL uses local tools (initdb, pg_ctl, pg_dump, pg_restore,
createdb and psql), as a user allowed to start an unprivileged cluster.
"""

import argparse
import ast
import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

from installation_probe import version_number

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deploy/installers"))

from local_source import copy_files, files  # noqa: E402
from recovery_baseline import export_previous  # noqa: E402
from smoke_restore import site_environment  # noqa: E402

PROBE = Path(__file__).with_name("upgrade_probe.py")
BASELINE = "v1.3.1"
# The maintenance build verifies media digests before restoring the archive.
SUPPORTED_1X = (1, 9, 1)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(*cmd, env, cwd=None, stdin=None, allowed=(0,), **options):
    """Hide credentials and raw child output in failures and reports."""
    try:
        process = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.DEVNULL if cmd[0] == "pg_ctl" else subprocess.PIPE,
            stderr=subprocess.DEVNULL if cmd[0] == "pg_ctl" else subprocess.PIPE,
            timeout=240,
            input=stdin,
            **options,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{Path(cmd[0]).name} exceeded 240 seconds") from None
    if process.returncode not in allowed:
        tail = (process.stderr or process.stdout or "")[-1800:]
        for key in (
            "DATABASE_URL",
            "PGPASSWORD",
            "REDIS_URL",
            "MDHAPS_DRILL_PASSWORD",
            "JWT_SECRET_KEY",
            "SECRET_KEY",
        ):
            if env.get(key):
                tail = tail.replace(env[key], "[redacted]")
        raise RuntimeError(f"{Path(cmd[0]).name} exited {process.returncode}: {tail}")
    return (process.stdout or "").strip()


@dataclass(frozen=True)
class Release:
    root: Path
    version: str
    sha256: str
    commit: str | None

    @property
    def numeric(self):
        return version_number(self.version)[:3]

    def python(self, env, *args, **kw):
        return run(sys.executable, "-B", *args, env=env, cwd=self.root / "core/api", **kw)


def release(source, destination):
    """Execute a clean snapshot, without picking up any developer .env or databases."""
    commit = None
    source_ref = source
    if isinstance(source, str):
        exported = destination.with_name(destination.name + "-export")
        # Resolve version tags explicitly, even if a branch has the same name.
        ref = "refs/tags/" + source if source != BASELINE and re.fullmatch(r"v1\.[0-9]+\.[0-9]+", source) else source
        commit = export_previous(exported, ref)
        source = exported
    tree = files(source.resolve(strict=True))
    selected = {
        name: path
        for name, path in tree.items()
        if name in ("package.json", "core/api/alembic.ini")
        or name.startswith(
            ("core/api/app/", "core/api/alembic/", "core/api/scripts/", "examples/page-builder/")
        )
        or (name.startswith("themes/") and name.endswith("/theme.json"))
    }
    copy_files(selected, destination)
    version = json.loads((destination / "package.json").read_text(encoding="utf8"))["version"]
    version_number(version)
    if isinstance(source_ref, str) and re.fullmatch(r"v1\.[0-9]+\.[0-9]+", source_ref):
        require("v" + version == source_ref, "Release tag and version disagree")
    module = ast.parse((destination / "core/api/app/__init__.py").read_text(encoding="utf-8-sig"))
    versions = [
        statement.value.value
        for statement in module.body
        if isinstance(statement, ast.Assign)
        and isinstance(statement.value, ast.Constant)
        and any(isinstance(target, ast.Name) and target.id == "__version__" for target in statement.targets)
    ]
    require(versions == [version], "Release and API version disagree")
    digest = hashlib.sha256()
    for name in sorted(selected):
        digest.update(name.encode() + b"\0")
        digest.update(hashlib.sha256((destination / name).read_bytes().replace(b"\r\n", b"\n")).digest())
    return Release(destination, version, digest.hexdigest(), commit)


def published_source(current, tags):
    """Select the newest previous stable 1.x tag, never counting a preview as a release."""
    releases = {
        version_number(tag[1:]): tag
        for tag in tags
        if re.fullmatch(r"v1\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", tag)
    }
    baseline = version_number(BASELINE[1:])
    previous = [v for v in releases if baseline <= v < version_number(current)]
    require(baseline in releases and previous, "Fetch the trusted v1.3.1 tag and all 1.x releases")
    return releases[max(previous)]


def paths(old, via, last, candidate, direct=False):
    require(old.version == "1.3.1", "Wrong baseline version")
    require(
        all(r.numeric[0] == 1 and "-" not in r.version for r in [*via, last]),
        "Previous 1.x snapshots must be stable 1.x releases",
    )
    require(candidate.numeric[0] in (1, 2), "Expected a 1.x rehearsal or 2.x candidate")
    if last.version == old.version:
        require(last.sha256 == old.sha256 and not via, "Only the identical baseline can be reused")
        require(candidate.numeric > old.numeric, "Candidate must follow baseline")
        return [[old, candidate]]
    steps = [old, *via, last, candidate]
    require(
        all(a.numeric < b.numeric for a, b in zip(steps, steps[1:], strict=False)),
        "Release versions must increase at each step",
    )
    routes = [steps, [last, candidate]]
    if direct:
        routes.append([old, candidate])
    return routes


@contextmanager
def database_cluster(engine, directory):
    """No external cluster or connection settings are used, even for rollback."""
    if engine == "sqlite":
        yield {}
        return
    env = site_environment(directory)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    password = secrets.token_hex(24)
    env.update(
        PGHOST="127.0.0.1",
        PGPORT=port,
        PGUSER="postgres",
        PGPASSWORD=password,
        PGCONNECT_TIMEOUT="5",
        PGDATABASE="postgres",
    )
    # Windows strips the Administrators SID from initdb's child process.
    # Grant only the invoking account access inside our new private folder.
    if os.name == "nt":
        identity = run("whoami", "/user", "/fo", "csv", "/nh", env=env)
        sid = re.search(r"S-1-[0-9-]+", identity)
        require(sid, "Windows user identity is unavailable")
        run("icacls", str(directory), "/inheritance:r", "/grant:r", "*" + sid.group() + ":(OI)(CI)F", env=env)
    secret = directory / "init-password"
    secret.write_text(password + "\n", encoding="ascii")
    secret.chmod(0o600)
    data = str(directory / "cluster")
    try:
        run(
            "initdb",
            "-D",
            data,
            "--no-locale",
            "--encoding=UTF8",
            "--auth=scram-sha-256",
            "--username=postgres",
            "--pwfile=" + str(secret),
            env=env,
        )
    finally:
        secret.unlink(missing_ok=True)
    # Detach the server from the pipe used to collect pg_ctl output on Windows.
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    flags = f"-h 127.0.0.1 -p {port}"
    if os.name != "nt":
        flags += " -c unix_socket_directories=''"
    run(
        "pg_ctl",
        "-D",
        data,
        "-o",
        flags,
        "-l",
        str(directory / "server.log"),
        "-w",
        "start",
        env=env,
        **options,
    )
    try:
        actual = run("psql", "-XAt", "-c", "show data_directory", env=env)
        require(Path(actual).resolve() == Path(data).resolve(), "Wrong PostgreSQL instance")
        yield {k: v for k, v in env.items() if k.startswith("PG")}
    finally:
        run("pg_ctl", "-D", data, "-m", "fast", "-w", "stop", env=env, **options)


def database(work, pg):
    work.mkdir(mode=0o700)
    env = site_environment(work)
    env.update(
        SEARCH_ENABLED="false",
        PYTHONUTF8="1",
        PLUGINS_DIR=str(work / "plugins"),
        OTEL_EXPORTER_OTLP_ENDPOINT="",
        FLEET_DIR="",
        THEME_RUNTIME_URL="",
    )
    if pg:
        name = "upgrade_" + secrets.token_hex(10)
        run("createdb", name, env={**env, **pg})
        env.update(pg)
        env.update(
            PGDATABASE=name,
            DATABASE_URL=(
                f"postgresql+asyncpg://postgres:{pg['PGPASSWORD']}@127.0.0.1:{pg['PGPORT']}/{name}"
            ),
        )
    return env


def preflight(candidate, env):
    target = candidate.version
    raw = candidate.python(env, "-m", "scripts.upgrade_preflight", "--target", target, allowed=(0, 2))
    result = json.loads(raw)
    require(
        result.get("format") == 1
        and result.get("tool_version") == candidate.version
        and result.get("target", {}).get("cms") == target
        and result["target"].get("api") == target
        and result.get("database", {}).get("read_only") is True,
        "Preflight target or format mismatch",
    )
    return {
        "target": target,
        "status": result["status"],
        "revision": result["database"]["revision"],
        "blockers": sorted({item["code"] for item in result["blockers"]}),
        "warnings": sorted({item["code"] for item in result["warnings"]}),
        "unknowns": sorted({item["code"] for item in result["unknowns"]}),
    }


def probe(code, env, action, count=0, media=None, *, excluded=0):
    args = json.dumps({"action": action, "count": count, "media": media, "excluded": excluded})
    source = PROBE.read_text(encoding="utf8")
    raw = code.python(env, "-c", source, stdin=args)
    record = json.loads(raw.split("UPGRADE_PROBE=")[-1])
    require(record["version"] == code.version, "Probe ran the wrong release")
    heads = code.python(env, "-m", "alembic", "heads")
    require(
        [line.split()[0] for line in heads.splitlines() if line.strip()] == [record["revision"]],
        "Unexpected schema revision",
    )
    code.python(env, "-m", "alembic", "check")
    return record


def inventory(env):
    return {
        key + "/" + path.relative_to(env[key]).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for key in ("UPLOADS_DIR", "CONFIG_DIR", "PLUGINS_DIR")
        for path in Path(env[key]).rglob("*")
        if path.is_file() and not path.name.startswith(".last-")
    }


def unchanged(expected, actual):
    if expected != actual:
        changes = sorted(key for key in set(expected) | set(actual) if expected.get(key) != actual.get(key))
        raise RuntimeError("Unexpected changes after migration or rollback: " + ", ".join(changes))


def archive(candidate, baseline, env, *args):
    return candidate.python(
        env,
        "scripts/backup.py",
        "--site-dir",
        str(baseline.root),
        "--plugins-dir",
        env["PLUGINS_DIR"],
        *args,
    )


@contextmanager
def redis_server(enabled):
    if not enabled:
        yield None
        return
    password = secrets.token_hex(24)
    container = run(
        "docker",
        "run",
        "--detach",
        "-p",
        "127.0.0.1::6379",
        "-e",
        "REDIS_PASSWORD",
        "redis:7-alpine",
        "sh",
        "-ec",
        'exec redis-server --requirepass "$REDIS_PASSWORD"',
        env={**os.environ, "REDIS_PASSWORD": password},
    )
    require(re.fullmatch("[0-9a-f]{64}", container), "Unexpected container ID")
    try:
        port = run("docker", "port", container, "6379", env=os.environ).rsplit(":", 1)[1]
        yield f"redis://:{password}@127.0.0.1:{int(port)}"
    finally:
        run("docker", "rm", "-fv", container, env=os.environ)


def exercise(work, engine, pg, route, redis):
    started = time.monotonic()
    base, candidate = route[0], route[-1]
    env = database(work / "source", pg)
    keys = {
        "MDHAPS_DRILL_PASSWORD": secrets.token_urlsafe(32),
        "SECRET_KEY": env["SECRET_KEY"],
        "JWT_SECRET_KEY": env["JWT_SECRET_KEY"],
    }
    env.update(keys)
    env["THEMES_DIR"] = str(base.root / "themes")
    if redis:
        env["REDIS_URL"] = redis + "/0"
    for key, name in (("CONFIG_DIR", "site.txt"), ("PLUGINS_DIR", "README.txt")):
        folder = Path(env[key])
        folder.mkdir()
        (folder / name).write_text("Before update", encoding="utf8")
    print(f"{engine}: {' -> '.join(r.version for r in route)}", flush=True)
    original = probe(base, env, "seed")
    before_files = inventory(env)
    backup_started = time.monotonic()
    archive(candidate, base, env, "create", "--label", "before-update")
    backups = list(Path(env["BACKUPS_DIR"]).glob("*before-update.tar.gz"))
    require(len(backups) == 1, "Backup not found")
    checks = [
        str(backups[0]),
        "--match-release",
        "--expected-revision",
        original["revision"],
    ]
    verification = json.loads(archive(candidate, base, env, "verify", *checks).splitlines()[-1])
    require(
        verification["app_version"] == base.version and verification["database"] == engine,
        "Backup identity mismatch",
    )
    backup_seconds = round(time.monotonic() - backup_started, 3)
    initial = preflight(candidate, env)
    require(initial["revision"] == original["revision"], "Wrong source schema")
    result = {
        "engine": engine,
        "route": [r.version for r in route],
        "source_revision": original["revision"],
        "backup_and_verify_seconds": backup_seconds,
        "source_api_sha256": verification["api_sha256"],
        "preflight_before": initial,
        "upgrades": [],
    }
    snapshot = original["after"]
    for i, code in enumerate(route[1:]):
        env["THEMES_DIR"] = str(code.root / "themes")
        if redis:
            env["REDIS_URL"] = redis + f"/{i+1}"
        print(f"{engine}: checking {code.version}", flush=True)
        start = time.monotonic()
        changed = probe(code, env, "upgrade", i, original["media"])
        unchanged(snapshot, changed["before"])
        # Every already accepted record must survive the new writes as well.
        snapshot = changed["after"]
        for key, value in changed["before"].items():
            if key == "leads":
                require(
                    all(snapshot[key].get(k) == v for k, v in value.items()),
                    "Earlier leads changed",
                )
            else:
                require(snapshot[key] == value, "Earlier record changed")
        unchanged(before_files, inventory(env))
        result["upgrades"].append(
            {
                "version": code.version,
                "revision": changed["revision"],
                "seconds": round(time.monotonic() - start, 3),
                "published_records": 2 + i + 1,
                "accepted_leads": len(snapshot["leads"]),
            }
        )
    final = preflight(candidate, env)
    require(final["revision"] == changed["revision"], "Wrong destination schema")
    result["preflight_after"] = final
    # Restore to a new, empty database with code that matches the archive. Do not use
    # downgrade() or re-run init_db: the archive alone must start the earlier release.
    start = time.monotonic()
    previous = database(work / "restored", pg)
    previous.update(keys)
    if redis:
        previous["REDIS_URL"] = redis + "/15"
    previous["THEMES_DIR"] = str(base.root / "themes")
    archive(candidate, base, previous, "restore", *checks, "--yes", "--no-safety-backup")
    restored = probe(base, previous, "rollback", 0, original["media"], excluded=len(route) - 1)
    unchanged(original["after"], restored["after"])
    unchanged(before_files, inventory(previous))
    require(restored["revision"] == original["revision"], "Restored schema mismatch")
    result["rollback"] = {
        "revision": restored["revision"],
        "restore_and_verify_seconds": round(time.monotonic() - start, 3),
        "missing_snapshot_records": 0,
        "missing_snapshot_leads": 0,
        "post_backup_publications_excluded": len(route) - 1,
        "post_backup_leads_excluded": len(route) - 1,
    }
    result["seconds"] = round(time.monotonic() - started, 3)
    print(
        f"{engine}: restored {base.version}, verified snapshot in {result['seconds']}s total",
        flush=True,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    last = parser.add_mutually_exclusive_group(required=True)
    last.add_argument("--latest-1x", type=Path, help="Trusted source tree of the last 1.x release")
    last.add_argument("--latest-ref", help="Trusted 1.x release tag or commit")
    last.add_argument("--latest-published", action="store_true", help="Select the latest stable local 1.x tag")
    parser.add_argument(
        "--via",
        type=Path,
        action="append",
        default=[],
        help="Intermediate 1.x tree before the latest 1.x (repeatable)",
    )
    parser.add_argument("--candidate", type=Path, default=ROOT)
    parser.add_argument("--engine", choices=("sqlite", "postgresql", "both"), default="both")
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="Run the two isolated engines concurrently (affects duration comparisons)",
    )
    parser.add_argument("--direct", action="store_true", help="Also test 1.3.1 directly to candidate")
    parser.add_argument(
        "--redis-docker",
        action="store_true",
        help="Use isolated Redis 7 rather than running without caching",
    )
    parser.add_argument(
        "--require-2",
        action="store_true",
        help="Refuse rehearsal builds and incomplete platform coverage",
    )
    parser.add_argument("--report", type=Path, help="New JSON file, never overwritten")
    args = parser.parse_args()
    if args.report and args.report.exists():
        parser.error("The report already exists")
    if args.require_2 and args.engine != "both":
        parser.error("Both engines are required")
    with tempfile.TemporaryDirectory(prefix="mdhaps-upgrade-") as temp:
        work = Path(temp).resolve()
        if args.latest_published:
            current = json.loads((args.candidate / "package.json").read_text(encoding="utf8"))["version"]
            tags = run("git", "tag", "--list", "v1.*", env=os.environ, cwd=ROOT).splitlines()
            args.latest_ref = published_source(current, tags)
        baseline = release(BASELINE, work / "baseline")
        latest = (
            baseline
            if args.latest_ref == BASELINE
            else release(args.latest_1x or args.latest_ref, work / "latest")
        )
        candidate = release(args.candidate, work / "candidate")
        if args.require_2 and latest.version == baseline.version:
            parser.error("A separate last 1.x release is required for 2.x acceptance")
        if args.require_2 and candidate.numeric[0] != 2:
            parser.error("Supply actual 2.x candidate sources")
        if args.require_2 and latest.numeric < SUPPORTED_1X:
            parser.error("The 2.x drill needs the last stable 1.x source tree (at least 1.9.1)")
        via = [release(p, work / f"via-{i}") for i, p in enumerate(args.via)]
        routes = paths(baseline, via, latest, candidate, args.direct or args.require_2)
        require(len(routes[0]) <= 16, "Too many intermediate versions")
        engines = ["sqlite", "postgresql"] if args.engine == "both" else [args.engine]
        report = {
            "format": 1,
            "candidate": candidate.version,
            "latest_1x": latest.version,
            "distinct_last_1x": latest.version != baseline.version,
            "two_ready": False,
            "coverage": {
                "release_baseline": BASELINE,
                "latest_1x_origin": "git" if latest.commit else "local source snapshot",
                "candidate_origin": "local source snapshot",
                "engines": engines,
                "parallel_engines": args.parallel and len(engines) > 1,
                "routes_per_engine": len(routes),
                "two_tested": candidate.numeric[0] == 2,
            },
            "runs": [],
            "sources": [
                {
                    "version": r.version,
                    "probe_tree_sha256": r.sha256,
                    "commit": r.commit,
                }
                for r in routes[0]
            ],
            "redis": "isolated" if args.redis_docker else "off",
        }

        def rehearse(engine, pg):
            runs = []
            for i, route in enumerate(routes):
                folder = work / f"{engine}-{i}"
                folder.mkdir()
                with redis_server(args.redis_docker) as redis:
                    runs.append(exercise(folder, engine, pg, route, redis))
            return runs

        if report["coverage"]["parallel_engines"]:
            # Prepare the cluster and its Windows ACL before either worker starts.
            # The only shared input is the read-only release source tree.
            with ExitStack() as stack:
                databases = [stack.enter_context(database_cluster(e, work)) for e in engines]
                pool = stack.enter_context(ThreadPoolExecutor(max_workers=len(engines)))
                for completed in pool.map(rehearse, engines, databases):
                    report["runs"].extend(completed)
        else:
            for engine in engines:
                with database_cluster(engine, work) as pg:
                    report["runs"].extend(rehearse(engine, pg))
        clean = all(
            result["status"] == "no_blockers_found" and not result["blockers"] and not result["unknowns"]
            for result in (r["preflight_after"] for r in report["runs"])
        )
        report["two_ready"] = (
            clean
            and candidate.numeric[0] == 2
            and latest.numeric >= SUPPORTED_1X
            and args.engine == "both"
            and len(routes) == 3
            and len(report["runs"]) == 6
        )
        output = json.dumps(report, sort_keys=True, indent=2)
        if args.report:
            with args.report.open("x", encoding="utf8") as fp:
                fp.write(output + "\n")
        print(output)
        require(clean, "Post-upgrade preflight has blockers or unknowns")
        if args.require_2:
            require(report["two_ready"], "The 2.x transition matrix is incomplete")


if __name__ == "__main__":
    main()
