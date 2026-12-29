"""Rehearse a local installation, service restart, real data upgrade and restore.

Run from a checkout with the trusted v1.3.1 tag. Each release is installed in
a fresh directory. This test does not reboot a machine or install OS services.
For actual server installation receipts use installation_probe.py on the VM.
"""

import argparse
import json
import os
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

import httpx

from installation_probe import confirm_rollback, login, publish, require, verify, version_number

ROOT = Path(__file__).resolve().parents[2]
HOST = "127.0.0.1"
EMAIL = "operator@example.org"
BASELINE = "v1.3.1"


def local_env():
    allowed = {
        "PATH",
        "HOME",
        "USERPROFILE",
        "SYSTEMROOT",
        "WINDIR",
        "TEMP",
        "TMP",
        "TMPDIR",
        "LOCALAPPDATA",
        "APPDATA",
        "PROGRAMFILES",
        "PROGRAMDATA",
        "COMSPEC",
        "PATHEXT",
        "HOMEDRIVE",
        "HOMEPATH",
        "PNPM_HOME",
        "PIP_CACHE_DIR",
        "COREPACK_HOME",
        "CI",
        "PLAYWRIGHT_BROWSERS_PATH",
        "XDG_CACHE_HOME",
    }
    return {
        **{k: v for k, v in os.environ.items() if k.upper() in allowed},
        "HUSKY": "0",
        "PYTHONUTF8": "1",
        "NEXT_TELEMETRY_DISABLED": "1",
    }


def python(site):
    return site / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def release(site):
    return json.loads((site / "package.json").read_text(encoding="utf8"))["version"]


def run(*args, cwd, env):
    subprocess.run(args, cwd=cwd, env=env, check=True, timeout=1200)


def ports():
    with ExitStack() as stack:
        result = []
        while len(result) < 3:
            sock = stack.enter_context(socket.socket())
            sock.bind((HOST, 0))
            result.append(sock.getsockname()[1])
        return tuple(result)


@contextmanager
def cache(fixture):
    if fixture:
        from fakeredis import TcpFakeServer

        class Fixture(TcpFakeServer):
            def handle_error(self, request, client_address):
                # Windows closes the API process and all TCP handles at once.
                if not isinstance(sys.exception(), ConnectionResetError):
                    super().handle_error(request, client_address)

        server = Fixture((HOST, 0))
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"redis://{HOST}:{server.server_address[1]}"
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
        return
    password = secrets.token_hex(32)
    cid = subprocess.check_output(
        [
            "docker",
            "run",
            "--detach",
            "-p",
            f"{HOST}::6379",
            "-e",
            "REDIS_PASSWORD",
            "redis:7-alpine",
            "sh",
            "-ec",
            'exec redis-server --requirepass "$REDIS_PASSWORD"',
        ],
        env=dict(os.environ, REDIS_PASSWORD=password),
        text=True,
    ).strip()
    require(len(cid) == 64 and int(cid, 16), "Invalid temporary container identifier")
    try:
        binding = subprocess.check_output(["docker", "port", cid, "6379"], text=True).strip()
        require(binding.startswith(HOST + ":"), "Redis must bind only to loopback")
        yield f"redis://:{password}@{binding}"
    finally:
        subprocess.run(["docker", "rm", "-fv", cid], check=True, stdout=subprocess.DEVNULL)


def install(site, env, redis, password, studio=False):
    require(
        not (site / "data/mdhaps.db").exists() and not (site / "core/api/.env").exists(),
        "Expected a fresh release export",
    )
    private = dict(
        env,
        MDHAPS_PYTHON=sys.executable,
        MDHAPS_ADMIN_EMAIL=EMAIL,
        MDHAPS_ADMIN_PASSWORD=password,
        MDHAPS_REDIS_URL=redis,
    )
    run("node", "install.js", "--check", cwd=site, env=private)
    run("node", "install.js", "--yes", cwd=site, env=private)
    targets = ["--filter=@mdhaps/admin", "--filter=@mdhaps/theme-default"]
    if studio:
        targets.append("--filter=@mdhaps/theme-studio")
    run(shutil.which("pnpm"), "turbo", "run", "build", "--concurrency=1", *targets, cwd=site, env=env)


def stop(process):
    if process.poll() is None:
        if os.name == "nt":
            # The Windows venv launcher can leave a python.exe child running.
            subprocess.run(
                ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            process.terminate()
        try:
            process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@contextmanager
def services(site, env, http_ports, theme="default"):
    api_port, site_port, admin_port = http_ports
    api, public, admin = (f"http://{HOST}:{p}" for p in http_ports)
    admin_login = admin + "/login"
    server_env = dict(
        env,
        ADMIN_ORIGINS=admin,
        CORS_ORIGINS=admin + "," + public,
        THEME_REVALIDATE_URL="",
        THEME_RUNTIME_URL=public + "/api/theme-runtime",
        THEMES_DIR=str(site / "themes"),
        MDHAPS_API_URL=api + "/api",
        SEARCH_ENABLED="false",
        PLUGIN_HOST_URL="",
        CLICKHOUSE_HOST="",
    )
    with ExitStack() as stack, httpx.Client(base_url=api, trust_env=False, timeout=40) as client:
        processes = []
        for directory, port in (
            ("core/api", api_port),
            ("themes/" + theme, site_port),
            ("core/admin", admin_port),
        ):
            command = (
                [
                    python(site),
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--no-access-log",
                    "--host",
                    HOST,
                    "--port",
                    str(port),
                ]
                if directory == "core/api"
                else ["node", "node_modules/next/dist/bin/next", "start", "-H", HOST, "-p", str(port)]
            )
            process = subprocess.Popen(command, cwd=site / directory, env=server_env)
            processes.append(process)
            stack.callback(stop, process)
        deadline = time.monotonic() + 150
        for url in (api + "/api/health", admin_login, public + "/api/theme-runtime"):
            while time.monotonic() < deadline and all(p.poll() is None for p in processes):
                try:
                    if client.get(url, timeout=5).status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("Readiness failed on " + url)
        require(
            client.get(public + "/api/theme-runtime").json()["theme"] == theme, "Wrong Next.js build"
        )
        yield client, public, admin_login


def studio(candidate, work, env, http_ports, credentials):
    # A separate site uses the same binaries, a different database and config.
    root = work / "studio"
    root.mkdir()
    redis = next(
        line.split("=", 1)[1]
        for line in (candidate / "core/api/.env").read_text(encoding="utf8").splitlines()
        if line.startswith("REDIS_URL=")
    )
    local = dict(
        env,
        REDIS_URL=redis.rsplit("/", 1)[0] + "/3",
        DATABASE_URL="sqlite+aiosqlite:///" + (root / "studio.db").as_posix(),
        CONFIG_DIR=str(root / "config"),
        UPLOADS_DIR=str(root / "uploads"),
        BACKUPS_DIR=str(root / "backups"),
        THEMES_DIR=str(candidate / "themes"),
    )
    api = candidate / "core/api"
    command = (
        "import asyncio, os; from app.db.init_db import init_database; "
        "asyncio.run(init_database(os.environ['DATABASE_URL'], os.environ['EMAIL'], os.environ['PASSWORD']))"
    )
    run(
        python(candidate),
        "-c",
        command,
        cwd=api,
        env=dict(local, EMAIL=credentials["email"], PASSWORD=credentials["password"]),
    )
    with services(candidate, local, http_ports, theme="studio") as (client, public, admin):
        access = (
            client.post("/api/auth/login", json=credentials).raise_for_status().json()["access_token"]
        )
        sample = candidate / "examples/studio"
        run(
            python(candidate),
            "-m",
            "scripts.site_bundle",
            "import",
            sample / "site.json",
            "--content",
            sample / "content.json",
            "--apply",
            "--url",
            str(client.base_url).rstrip("/"),
            cwd=api,
            env=dict(local, MDHAPS_TOKEN=access),
        )
        headers = login(client, credentials, release(candidate), "studio", admin)
        record = publish(client, headers, "studio")
        verify(client, headers, "studio", public, record)
    with services(candidate, local, http_ports, theme="studio") as (client, public, admin):
        headers = login(client, credentials, release(candidate), "studio", admin)
        verify(client, headers, "studio", public, record)


def exercise(previous, candidate, work, env, http_ports, password):
    source, target = release(previous), release(candidate)
    require(
        source == BASELINE[1:] and version_number(target) > version_number(source),
        "Expected v1.3.1 and a newer release",
    )
    credentials = {"email": EMAIL, "password": password}
    results = {
        "os": platform.system(),
        "source": source,
        "target": target,
        "os_reboot_verified": False,
        "steps": [],
    }

    def passed(step):
        results["steps"].append(step)
        print("PASS", step, flush=True)

    def archive(site, *args):
        run(
            python(candidate),
            candidate / "core/api/scripts/backup.py",
            "--site-dir",
            site,
            "--dir",
            work / "archive",
            *args,
            cwd=site / "core/api",
            env=env,
        )

    with services(previous, env, http_ports) as (client, public, admin):
        headers = login(client, credentials, source, "default", admin)
        record = publish(client, headers, "default")
        verify(client, headers, "default", public, record)
        passed("previous-install")

    with services(previous, env, http_ports) as (client, public, admin):
        headers = login(client, credentials, source, "default", admin)
        verify(client, headers, "default", public, record)
        passed("previous-service-restart")

    archive(previous, "create", "--label", "before-upgrade")
    (backup,) = (work / "archive").glob("*.tar.gz")
    archive(previous, "verify", backup, "--match-release", "--expected-revision", "028")
    passed("backup")

    with services(candidate, env, http_ports) as (client, public, admin):
        headers = login(client, credentials, target, "default", admin)
        fresh = publish(client, headers, "default")
        verify(client, headers, "default", public, fresh)
        passed("candidate-install")

    with services(candidate, env, http_ports) as (client, public, admin):
        headers = login(client, credentials, target, "default", admin)
        verify(client, headers, "default", public, fresh)
        passed("candidate-service-restart")

    archive(candidate, "restore", backup, "--expected-revision", "028", "--yes", "--no-safety-backup")
    run(python(candidate), "app/db/init_db.py", cwd=candidate / "core/api", env=env)
    with services(candidate, env, http_ports) as (client, public, admin):
        headers = login(client, credentials, target, "default", admin)
        verify(client, headers, "default", public, record)
        confirm_rollback(client, headers, "default", fresh)
        upgraded = publish(client, headers, "default")
        verify(client, headers, "default", public, upgraded)
        passed("upgraded-with-data")

    # Restore to a nonexistent database. An untouched old install must not pass by accident.
    database = previous / "data/mdhaps.db"
    database.rename(database.with_suffix(".original"))
    started = time.monotonic()
    archive(
        previous,
        "restore",
        backup,
        "--match-release",
        "--expected-revision",
        "028",
        "--yes",
        "--no-safety-backup",
    )
    with services(previous, env, http_ports) as (client, public, admin):
        headers = login(client, credentials, source, "default", admin)
        verify(client, headers, "default", public, record)
        confirm_rollback(client, headers, "default", upgraded)
        results["rollback_seconds"] = round(time.monotonic() - started, 2)
        passed("restored-release-and-data")

    studio(candidate, work, env, http_ports, credentials)
    passed("studio-install-and-service-restart")

    # The Studio example uses two additional temporary databases and its own ports.
    run(python(candidate), "examples/studio/smoke.py", cwd=candidate, env=env)
    passed("studio-browser")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--tcp-fixture",
        action="store_true",
        help="Use an isolated Redis protocol emulator on runners without Linux containers",
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("The installation report already exists")
    sys.path.insert(0, str(ROOT / "deploy/installers"))
    from local_source import files, copy_files
    from recovery_baseline import export_previous

    http_ports = ports()
    api, public, admin = (f"http://{HOST}:{p}" for p in http_ports)
    env = dict(
        local_env(), NEXT_PUBLIC_API_URL=api, NEXT_PUBLIC_SITE_URL=public, NEXT_PUBLIC_ADMIN_URL=admin
    )
    password = secrets.token_hex(24)
    with tempfile.TemporaryDirectory(prefix="mdhaps-install-") as tmp, cache(args.tcp_fixture) as redis:
        work = Path(tmp).resolve()
        previous, candidate = work / "previous", work / "candidate"
        export_previous(previous, BASELINE)
        copy_files(files(ROOT), candidate)
        install(previous, env, redis + "/1", password)
        install(candidate, env, redis + "/2", password, studio=True)
        result = exercise(previous, candidate, work, env, http_ports, password)
        result["redis"] = "fakeredis-tcp" if args.tcp_fixture else "redis:7-alpine"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
