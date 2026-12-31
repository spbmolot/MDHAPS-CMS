"""Rehearse a local installation, service restart, real data upgrade and restore.

Run --clean in a verified source archive, or use a checkout with the trusted
v1.3.1 tag for the full upgrade exercise. Each installation gets a fresh path,
database and Redis namespace. This test does not reboot a machine or install
OS services. For server installation receipts use installation_probe.py on the VM.
"""

import argparse
import html
import json
import os
import platform
import re
import secrets
import shutil
import signal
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
        "TURBO_TELEMETRY_DISABLED": "1",
    }


def python(site):
    return site / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def release(site):
    return json.loads((site / "package.json").read_text(encoding="utf8"))["version"]


def run(*args, cwd, env):
    # pnpm launches Turbo and Next.js. Leaving either alive on timeout races
    # TemporaryDirectory cleanup and can hide the original build error.
    with subprocess.Popen(args, cwd=cwd, env=env, start_new_session=os.name != "nt") as process:
        try:
            code = process.wait(timeout=1200)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            if os.name == "nt":
                stop(process)
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            raise
        if code:
            raise subprocess.CalledProcessError(code, args)


def ports():
    with ExitStack() as stack:
        result = []
        while len(result) < 3:
            sock = stack.enter_context(socket.socket())
            sock.bind((HOST, 0))
            result.append(sock.getsockname()[1])
        return tuple(result)


@contextmanager
def cache(fixture, local_redis=False):
    if local_redis:
        # For disposable Linux build containers without a Docker socket.
        # Do not connect to a pre-existing Redis, even if the port was reclaimed.
        password = secrets.token_hex(32)
        port = ports()[0]
        with tempfile.TemporaryDirectory(prefix="mdhaps-redis-") as tmp:
            process = subprocess.Popen(
                ["redis-server", "-"],
                cwd=tmp,
                env=local_env(),
                stdin=subprocess.PIPE,
            )
            try:
                process.stdin.write(
                    f'bind {HOST}\nport {port}\nrequirepass {password}\nsave ""\nappendonly no\n'.encode()
                )
                process.stdin.close()
                for _ in range(100):
                    require(process.poll() is None, "Private Redis could not start")
                    try:
                        with socket.create_connection((HOST, port), timeout=1) as connection:
                            connection.sendall(f"AUTH {password}\r\n".encode())
                            require(connection.recv(5) == b"+OK\r\n", "Private Redis failed")
                            break
                    except OSError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("Private Redis timed out")
                yield f"redis://:{password}@{HOST}:{port}"
            finally:
                stop(process)
        return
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


def install(site, env, redis, password, theme="default"):
    require(theme in {"default", "studio"}, "Unknown theme")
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
    # Old releases only understand the original Default invocation.
    options = ("--theme", "studio") if theme == "studio" else ()
    run("node", "install.js", "--check", *options, cwd=site, env=private)
    run("node", "install.js", "--yes", *options, cwd=site, env=private)
    targets = ["--filter=@mdhaps/admin", f"--filter=@mdhaps/theme-{theme}"]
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
        if release(site) != BASELINE[1:]:
            run(
                python(site), "-I", site / "deploy/installers/verify_theme.py",
                theme, str(site_port), str(api_port), cwd=site, env=server_env,
            )
        yield client, public, admin_login


def studio_languages(site, client, public):
    """Only for fresh automated installs. A configured customer may edit these titles."""
    examples = site / "examples/studio"
    translations = json.loads((examples / "translations.json").read_text(encoding="utf8"))
    entries = json.loads((examples / "content.json").read_text(encoding="utf8"))
    titles = {code: values["house"]["title"] for code, values in translations.items()}
    titles["ru"] = next(item["fields"]["title"] for item in entries if item["slug"] == "house")
    require(set(titles) == set("ru en de es fr hi pt ar ja zh".split()), "Incomplete language pack")
    for lang, title in titles.items():
        page = client.get(public + "/services/house", params={"lang": lang}).raise_for_status()
        first = re.search(r"<html\b[^>]*>", page.text)
        heading = re.search(r"<h1\b[^>]*>([^<]*)</h1>", page.text)
        direction = "rtl" if lang == "ar" else "ltr"
        require(
            first and f'lang="{lang}"' in first[0] and f'dir="{direction}"' in first[0]
            and heading and html.unescape(heading[1]) == title,
            f"Unexpected initial Studio translation or page direction for {lang}",
        )


def fresh(site, env, http_ports, credentials, theme):
    """Verify installation state and read/write after stopping all three processes."""
    target = release(site)
    api_port, public_port, admin_port = map(str, http_ports)
    run(
        "node", "start.js", "--check", cwd=site,
        env=dict(env, API_PORT=api_port, THEME_PORT=public_port, ADMIN_PORT=admin_port),
    )
    with services(site, env, http_ports, theme) as (client, public, admin):
        headers = login(client, credentials, target, theme, admin)
        if theme == "studio":
            studio_languages(site, client, public)
        record = publish(client, headers, theme)
        verify(client, headers, theme, public, record)
    print("PASS", theme, "install", flush=True)

    with services(site, env, http_ports, theme) as (client, public, admin):
        headers = login(client, credentials, target, theme, admin)
        if theme == "studio":
            studio_languages(site, client, public)
        verify(client, headers, theme, public, record)
        another = publish(client, headers, theme)
        verify(client, headers, theme, public, another)
        verify(client, headers, theme, public, record)
    print("PASS", theme, "service restart", flush=True)
    return record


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

    fresh_record = fresh(candidate, env, http_ports, credentials, "default")
    passed("candidate-install")
    passed("candidate-service-restart")

    archive(candidate, "restore", backup, "--expected-revision", "028", "--yes", "--no-safety-backup")
    run(python(candidate), "app/db/init_db.py", cwd=candidate / "core/api", env=env)
    with services(candidate, env, http_ports) as (client, public, admin):
        headers = login(client, credentials, target, "default", admin)
        verify(client, headers, "default", public, record)
        confirm_rollback(client, headers, "default", fresh_record)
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

    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--clean", action="store_true",
        help="Only install and restart Default and Studio. No Git history or browser required.",
    )
    store = parser.add_mutually_exclusive_group()
    store.add_argument(
        "--redis-server", action="store_true",
        help="Launch a private local redis-server instead of a Docker container",
    )
    store.add_argument(
        "--tcp-fixture",
        action="store_true",
        help="Use an isolated Redis protocol emulator on runners without Linux containers",
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("The installation report already exists")
    sys.path.insert(0, str(ROOT / "deploy/installers"))
    from local_source import files, copy_files

    http_ports = ports()
    api, public, admin = (f"http://{HOST}:{p}" for p in http_ports)
    env = dict(
        local_env(), NEXT_PUBLIC_API_URL=api, NEXT_PUBLIC_SITE_URL=public, NEXT_PUBLIC_ADMIN_URL=admin
    )
    password = secrets.token_hex(24)
    with (
        tempfile.TemporaryDirectory(prefix="mdhaps-install-") as tmp,
        cache(args.tcp_fixture, args.redis_server) as redis,
    ):
        work = Path(tmp).resolve()
        previous, candidate, studio = work / "previous", work / "candidate", work / "studio"
        source = files(ROOT)
        credentials = {"email": EMAIL, "password": password}
        if not args.clean:
            from recovery_baseline import export_previous

            export_previous(previous, BASELINE)
            install(previous, env, redis + "/1", password)
        copy_files(source, candidate)
        install(candidate, env, redis + "/2", password)
        if args.clean:
            fresh(candidate, env, http_ports, credentials, "default")
            result = {
                "os": platform.system(),
                "target": release(candidate),
                "os_reboot_verified": False,
                "steps": ["candidate-install", "candidate-service-restart"],
            }
        else:
            result = exercise(previous, candidate, work, env, http_ports, password)

        # Studio must work straight from the installer without a manual API import.
        copy_files(source, studio)
        install(studio, env, redis + "/3", password, theme="studio")
        fresh(studio, env, http_ports, credentials, "studio")
        result["steps"].extend(["studio-install-and-service-restart", "studio-ten-languages"])
        if not args.clean:
            run(python(studio), "examples/studio/smoke.py", cwd=studio, env=env)
            result["steps"].append("studio-browser")
        result["redis"] = (
            "fakeredis-tcp" if args.tcp_fixture else "redis-server" if args.redis_server else "redis:7-alpine"
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
