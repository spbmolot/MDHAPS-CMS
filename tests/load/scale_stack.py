"""Local, authenticated, disposable scale lab. No caller-provided DB or origin."""
import asyncio
import os
import re
import secrets
import socket
import subprocess
import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import asyncpg
import httpx

from lab import API_DIR, HOST, THEME, origin, stop
from large_catalog import seed

EMAIL = "owner@example.org"
PG_PORT = 65389
API = origin(65390)
SITE = origin(65391)
RENDER_PORT = 65395


def isolated_env():
    names = "systemroot windir userprofile home path temp tmp localappdata programdata programfiles appdata comspec pathext homedrive homepath lang lc_all ld_library_path".split()
    return {key: val for key, val in os.environ.items() if key.lower() in names}


def private_folder(folder):
    if os.name != "nt":
        folder.chmod(0o700)
        return
    sid = (
        re.search(
            rb"S-1-[0-9-]+",
            subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"]),
        )
        .group()
        .decode("ascii")
    )
    subprocess.run(
        ["icacls", str(folder), "/inheritance:r", "/grant:r", "*" + sid + ":(OI)(CI)F"],
        check=True,
        stdout=subprocess.DEVNULL,
    )


@contextmanager
def stack(size, *, render_workers=0):
    if not (THEME / ".next/BUILD_ID").is_file():
        raise ValueError("Build the default theme first")
    for project in (API_DIR, THEME):
        if any(
            path.name not in (".env.example", ".env.sample")
            for path in project.glob(".env*")
        ):
            raise ValueError("Run in an isolated checkout without environment files")
    ports = [PG_PORT, 65390, 65391, 65392, 65393]
    if render_workers:
        ports.append(RENDER_PORT)
    for port in ports:
        with socket.socket() as sock:
            sock.bind((HOST, port))
    with ExitStack() as cleanup:
        folder = Path(cleanup.enter_context(TemporaryDirectory(prefix="mdhaps-scale-")))
        private_folder(folder)
        pg = folder / "pg"
        key = secrets.token_hex(32)
        db = "mdhaps_scale_" + secrets.token_hex(6)
        env = dict(
            isolated_env(),
            PGUSER="postgres",
            PGPORT=str(PG_PORT),
            PGHOST=HOST,
            PGCONNECT_TIMEOUT="5",
            PGPASSWORD=key,
            PYTHONIOENCODING="utf8",
            PYTHONUTF8="1",
        )
        pw = folder / "pg-init"
        pw.write_text(key + "\n", encoding="ascii")

        def call(*args):
            subprocess.run(
                list(args),
                env=env,
                check=True,
                stdout=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        call(
            "initdb",
            "-D",
            str(pg),
            "--no-locale",
            "--encoding=UTF8",
            "--auth=scram-sha-256",
            "--username=postgres",
            "--pwfile=" + str(pw),
        )
        pw.unlink()
        # Use only loopback TCP. The system socket directory may belong to another user.
        sockets = " -c unix_socket_directories=''" if os.name != "nt" else ""
        # Keep PostgreSQL durability enabled, even during the worker outage.
        call(
            "pg_ctl",
            "-D",
            str(pg),
            "-l",
            str(folder / "postgres.log"),
            "-o",
            f"-h {HOST} -p {PG_PORT} -c jit=off -c shared_buffers=1GB -c max_wal_size=4GB{sockets}",
            "-w",
            "start",
        )
        cleanup.callback(call, "pg_ctl", "-D", str(pg), "-m", "fast", "-w", "stop")
        call("createdb", db)
        password = secrets.token_hex(32)
        cid = subprocess.check_output(
            [
                "docker",
                "run",
                "--detach",
                "-p",
                HOST + "::6379",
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
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise RuntimeError("Unexpected Redis container")
        cleanup.callback(
            subprocess.run,
            ["docker", "rm", "-fv", cid],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        redis_port = (
            subprocess.check_output(["docker", "port", cid, "6379"], text=True)
            .strip()
            .rsplit(":", 1)[1]
        )
        url = f"postgresql+asyncpg://postgres:{key}@{HOST}:{PG_PORT}/{db}"
        admin = secrets.token_urlsafe(32) + "Aa1!"
        cfg = dict(
            isolated_env(),
            DATABASE_URL=url,
            REDIS_URL=f"redis://:{password}@{HOST}:{redis_port}/0",
            ADMIN_ORIGINS=API,
            CORS_ORIGINS=API + "," + SITE,
            APPEARANCE_ORIGINS=SITE,
            ENVIRONMENT="development",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES="300",
            SECRET_KEY=secrets.token_hex(32),
            JWT_SECRET_KEY=secrets.token_hex(32),
            THEME_REVALIDATE_URL=SITE + "/api/revalidate",
            REVALIDATE_SECRET=secrets.token_hex(32),
            PYTHONUTF8="1",
            PYTHONIOENCODING="utf8",
            DEBUG="false",
            LOG_LEVEL="WARNING",
            SEARCH_ENABLED="false",
            PLUGIN_HOST_URL="",
            CLICKHOUSE_HOST="",
            OTEL_EXPORTER_OTLP_ENDPOINT="",
            CONFIG_DIR=str(folder / "config"),
            UPLOADS_DIR=str(folder / "uploads"),
            BACKUPS_DIR=str(folder / "backups"),
            FLEET_DIR="",
            DB_POOL_SIZE="20",
            DB_POOL_MAX_OVERFLOW="10",
            SYNC_LEASE_SECONDS="10",
            SYNC_EXTERNAL_WORKER="true",
        )
        subprocess.run(
            [
                sys.executable,
                "app/db/init_db.py",
                "--admin-email",
                EMAIL,
                "--admin-password=" + admin,
            ],
            cwd=API_DIR,
            env=cfg,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        print("PostgreSQL and Redis ready, preparing synthetic content", flush=True)
        asyncio.run(seed(url, EMAIL, size))
        yield folder, cfg, admin


def start(folder, name, cmd, cwd, env):
    with (folder / (name + ".log")).open("ab") as output:
        return subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )


async def ready(url, proc):
    async with httpx.AsyncClient(trust_env=False) as client:
        for _ in range(180):
            if proc.poll() is not None:
                raise RuntimeError("Server exited before " + url)
            try:
                if (await client.get(url)).is_success:
                    return
            except httpx.HTTPError:
                pass
            await asyncio.sleep(0.5)
    raise RuntimeError("Server did not start: " + url)


class Servers:
    def __init__(self, folder, env, *, render_workers=0):
        self.folder, self.env = folder, env
        self.worker = None
        self.render_api = None
        self.render_workers = render_workers
        self.render_origin = origin(RENDER_PORT) if render_workers else API

    @contextmanager
    def running(self):
        with ExitStack() as resources:
            self.theme = start(
                self.folder,
                "site",
                [
                    "node",
                    "node_modules/next/dist/bin/next",
                    "start",
                    "-H",
                    HOST,
                    "-p",
                    "65391",
                ],
                THEME,
                dict(
                    isolated_env(),
                    NEXT_TELEMETRY_DISABLED="1",
                    MDHAPS_API_URL=self.render_origin + "/api",
                    NEXT_PUBLIC_API_URL=API,
                    NEXT_PUBLIC_SITE_URL=SITE,
                    REVALIDATE_SECRET=self.env["REVALIDATE_SECRET"],
                ),
            )
            resources.callback(stop, self.theme)
            self.api = start(
                self.folder,
                "api",
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    HOST,
                    "--port",
                    "65390",
                    "--no-access-log",
                    "--log-level",
                    "warning",
                ],
                API_DIR,
                self.env,
            )
            resources.callback(stop, self.api)
            self.resume()
            resources.callback(self.pause)
            asyncio.run(ready(API + "/api/health", self.api))
            if self.render_workers:
                # Only the two Next.js servers use this origin. Keep the
                # public API, forms, analytics, search and audit owner intact.
                self.render_api = start(
                    self.folder,
                    "render-api",
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app.main:app",
                        "--host",
                        HOST,
                        "--port",
                        str(RENDER_PORT),
                        "--workers",
                        str(self.render_workers),
                        "--no-access-log",
                        "--log-level",
                        "warning",
                        "--timeout-keep-alive",
                        "30",
                    ],
                    API_DIR,
                    dict(self.env, DB_POOL_SIZE="8", DB_POOL_MAX_OVERFLOW="2"),
                )
                resources.callback(stop, self.render_api)
                asyncio.run(ready(self.render_origin + "/api/health", self.render_api))
            asyncio.run(ready(SITE + "/api/theme-runtime", self.theme))
            yield self

    def resume(self):
        if self.worker is not None:
            raise RuntimeError("Worker already active")
        self.worker = start(
            self.folder,
            "worker",
            [sys.executable, "-m", "scripts.sync_worker"],
            API_DIR,
            self.env,
        )

    def pause(self):
        if self.worker is not None:
            stop(self.worker)
            self.worker = None

    def connect(self):
        return asyncpg.connect(
            self.env["DATABASE_URL"].replace("postgresql+asyncpg:", "postgresql:")
        )
