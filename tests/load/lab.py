"""Disposable loopback-only stack. Use an isolated checkout and dedicated local PostgreSQL."""
import asyncio
import os
import secrets
import socket
import subprocess
import sys
from contextlib import AsyncExitStack, suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import quote

import aiohttp
import asyncpg
import httpx
import psutil
from aiohttp import web
from yarl import URL

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "core/api"
THEME = ROOT / "themes/default"
HOST = "127.0.0.1"
MEILI_PORTS = (63616, 63619)
LEASE = 6
HOP = {
    "connection",
    "keep-alive",
    "transfer-encoding",
    "content-length",
    "upgrade",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
}


def origin(port):
    return f"http://{HOST}:{port}"


async def docker(*args):
    result = await asyncio.to_thread(
        subprocess.run,
        ["docker", *args],
        check=True,
        stdout=subprocess.PIPE,
        timeout=90,
    )
    return result.stdout.decode().strip()


def stop(proc):
    if proc.poll() is None:
        with suppress(psutil.NoSuchProcess):
            for child in psutil.Process(proc.pid).children(recursive=True):
                with suppress(psutil.NoSuchProcess):
                    child.kill()
        proc.kill()
    proc.wait(timeout=15)


def headers(received):
    return [(k, v) for k, v in received.items() if k.lower() not in HOP]


def check_checkout():
    if not (THEME / ".next/BUILD_ID").is_file():
        raise RuntimeError("Build the default theme before running the lab")
    if (
        any((API_DIR / name).exists() for name in [".env", ".env.local"])
        or list(THEME.glob(".env*local"))
        or (THEME / ".env").exists()
        or (THEME / ".env.production").exists()
    ):
        raise RuntimeError("Run from an isolated checkout without .env or .env.local")
    for port in range(63611, 63621):
        with socket.socket() as sock:
            sock.bind((HOST, port))


class Lab(AsyncExitStack):
    api, site = origin(63611), origin(63613)
    workers = (origin(63614), origin(63615))
    email = "lab@mdhaps.test"
    delay = 0
    intercept = None

    async def __aenter__(self):
        await super().__aenter__()
        try:
            await self.start()
        except BaseException:
            await self.aclose()
            raise
        return self

    async def start(self):
        check_checkout()
        self.directory = Path(
            self.enter_context(TemporaryDirectory(prefix="mdhaps-load-"))
        )
        dbname = "mdhaps_load_" + secrets.token_hex(6)
        password, user = os.environ["PGPASSWORD"], os.environ["PGUSER"]
        port = int(os.environ["PGPORT"])
        dsn = f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}@{HOST}:{port}/"
        # Never accept an application DB URL. Create a unique DB and drop only that DB.
        pg = await asyncpg.connect(dsn + "postgres")
        self.push_async_callback(pg.close)
        await pg.execute(f"CREATE DATABASE {dbname}")
        self.push_async_callback(pg.execute, f"DROP DATABASE {dbname} WITH (FORCE)")
        self.db = await asyncpg.connect(dsn + dbname)
        self.push_async_callback(self.db.close)
        self.redis = await docker(
            "run",
            "-d",
            "--name",
            dbname + "-redis",
            "-p",
            f"{HOST}:63618:6379",
            "redis:7-alpine",
        )
        self.push_async_callback(docker, "rm", "-fv", self.redis)
        key = secrets.token_hex(24)
        meili = await docker(
            "run",
            "-d",
            "--name",
            dbname + "-search",
            "-p",
            f"{HOST}:63620:7700",
            "-e",
            "MEILI_NO_ANALYTICS=true",
            "-e",
            f"MEILI_MASTER_KEY={key}",
            "getmeili/meilisearch:v1.13.3",
        )
        self.push_async_callback(docker, "rm", "-fv", meili)
        self.password = secrets.token_urlsafe(24) + "Aa1!"
        self.env = dict(
            os.environ,
            ENVIRONMENT="development",
            DEBUG="false",
            SECRET_KEY=secrets.token_hex(32),
            JWT_SECRET_KEY=secrets.token_hex(32),
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES="120",
            ADMIN_ORIGINS=self.api,
            DATABASE_URL=dsn.replace("postgresql:", "postgresql+asyncpg:") + dbname,
            REDIS_URL=f"redis://{HOST}:63618/0?socket_connect_timeout=0.5",
            MEILISEARCH_MASTER_KEY=key,
            SEARCH_ENABLED="true",
            THEME_REVALIDATE_URL=origin(63617) + "/api/revalidate",
            REVALIDATE_SECRET=secrets.token_hex(24),
            SEARCH_SEMANTIC_ENABLED="false",
            SCHEDULER_INTERVAL_SECONDS="0.5",
            SYNC_LEASE_SECONDS=str(LEASE),
            DB_POOL_SIZE="5",
            DB_POOL_MAX_OVERFLOW="3",
            DB_POOL_TIMEOUT_SECONDS="5",
            CONFIG_DIR=str(self.directory / "config"),
            UPLOADS_DIR=str(self.directory / "uploads"),
            BACKUPS_DIR=str(self.directory / "backups"),
            NEXT_PUBLIC_SITE_URL=self.site,
            NEXT_PUBLIC_API_URL=self.api,
            MDHAPS_API_URL=self.api + "/api",
            NEXT_TELEMETRY_DISABLED="1",
            PLUGIN_HOST_URL="",
            THEME_RUNTIME_URL="",
            CLICKHOUSE_HOST="",
            OTEL_EXPORTER_OTLP_ENDPOINT="",
            NO_PROXY="127.0.0.1,localhost",
        )
        self.active = []
        self.processes = {}
        self.handles = {}
        self.cursor = 0
        self.proxy = await self.enter_async_context(
            aiohttp.ClientSession(
                cookie_jar=aiohttp.DummyCookieJar(),
                auto_decompress=False,
                timeout=aiohttp.ClientTimeout(total=45),
            )
        )
        for port in (63611, 63617, *MEILI_PORTS):
            await self.bind(port)
        self.public = await self.client(self.api)
        self.admin = await self.client(self.api)
        self.raw = await self.client(
            origin(63620), headers={"Authorization": "Bearer " + key}
        )
        await self.ready(origin(63620) + "/health")
        init = self.spawn(
            "init",
            [
                sys.executable,
                "app/db/init_db.py",
                "--admin-email",
                self.email,
                f"--admin-password={self.password}",
            ],
            API_DIR,
        )
        if await asyncio.to_thread(init.wait, timeout=90):
            raise RuntimeError("init_db failed")
        # Stagger startup so first-time schema/index creation is not part of the workload.
        await self.start_worker(0)
        await self.start_worker(1)
        self.theme = self.spawn(
            "theme",
            [
                "node",
                "node_modules/next/dist/bin/next",
                "start",
                "-H",
                HOST,
                "-p",
                "63613",
            ],
            THEME,
        )
        await self.ready(self.site + "/", self.theme)
        self.auth_lock = asyncio.Lock()
        self.auth_time = None
        await self.ensure_admin()
        await self.drain()

    async def ensure_admin(self):
        async with self.auth_lock:
            if self.auth_time is not None and monotonic() - self.auth_time < 90 * 60:
                return
            auth = await self.admin.post("/api/auth/login", json=self.credentials)
            self.admin.headers["Authorization"] = (
                "Bearer " + auth.raise_for_status().json()["access_token"]
            )
            self.auth_time = monotonic()

    @property
    def credentials(self):
        return {"email": self.email, "password": self.password}

    async def client(self, base, **kw):
        return await self.enter_async_context(
            httpx.AsyncClient(base_url=base, trust_env=False, timeout=30, **kw)
        )

    def spawn(self, name, argv, cwd, **updates):
        with (self.directory / f"{name}.log").open("ab") as log:
            p = subprocess.Popen(
                argv,
                cwd=cwd,
                env={**self.env, **updates},
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        self.callback(stop, p)
        return p

    async def start_worker(self, i):
        proc = self.spawn(
            f"api-{i}",
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                HOST,
                "--port",
                str(63614 + i),
                "--no-access-log",
            ],
            API_DIR,
            MEILISEARCH_URL=origin(MEILI_PORTS[i]),
        )
        self.processes[i] = proc
        await self.ready(self.workers[i] + "/api/health/editorial", proc)
        # Windows venv python.exe can be a launcher. Measure and suspend the
        # serving interpreter, not its waiting parent.
        root = psutil.Process(proc.pid)
        self.handles[i] = [root, *root.children(recursive=True)]
        self.active.append(i)

    async def ready(self, url, process=None):
        for _ in range(240):
            if process and process.poll() is not None:
                raise RuntimeError(
                    f"Process exited with {process.returncode} before {url}"
                )
            with suppress(httpx.TransportError):
                if (await self.public.get(url, timeout=3)).status_code in (
                    200,
                    307,
                    308,
                ):
                    return
            await asyncio.sleep(0.25)
        raise TimeoutError(url)

    async def drain(self, timeout=150):
        deadline = monotonic() + timeout
        while True:
            count = await self.db.fetchval("SELECT count(*) FROM sync_jobs")
            if not count:
                return
            if monotonic() > deadline:
                raise TimeoutError(f"{count} sync jobs remaining")
            await asyncio.sleep(0.2)

    async def pools(self):
        await self.ensure_admin()

        async def one(index):
            res = await self.admin.get(
                self.workers[index] + "/api/health/operations/pool"
            )
            return res.raise_for_status().json()["database_pool"]

        return await asyncio.gather(*(one(i) for i in self.active))

    def rss(self):
        def memory(p):
            try:
                return p.memory_info().rss
            except psutil.NoSuchProcess:
                return 0

        return {
            "api": sum(memory(p) for group in self.handles.values() for p in group),
            "theme": memory(psutil.Process(self.theme.pid)),
        }

    async def bind(self, port):
        async def relay(request):
            body = await request.read()
            if port == 63611:
                dest = self.workers[self.active[self.cursor % len(self.active)]]
                self.cursor += 1
            elif port == 63617:
                dest = self.site
                await asyncio.sleep(self.delay)
            else:
                dest = origin(63620)
                if self.intercept:
                    await self.intercept(MEILI_PORTS.index(port), request, body)
                if request.method != "GET" and "search" not in request.path:
                    await asyncio.sleep(self.delay)
            url = URL(dest + request.raw_path, encoded=True)
            try:
                async with self.proxy.request(
                    request.method,
                    url,
                    data=body,
                    headers=headers(request.headers),
                    allow_redirects=False,
                ) as response:
                    return web.Response(
                        status=response.status,
                        body=await response.read(),
                        headers=headers(response.headers),
                    )
            except (aiohttp.ClientError, TimeoutError):
                raise web.HTTPBadGateway()

        app = web.Application(client_max_size=16 * 1024**2)
        app.router.add_route("*", "/{path:.*}", relay)
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=2)
        await runner.setup()
        self.push_async_callback(runner.cleanup)
        await web.TCPSite(runner, HOST, port).start()
