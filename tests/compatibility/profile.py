"""Exercise two built, isolated releases through a loopback TLS proxy.

Requires a dedicated test Redis and search instance and a loopback test PG
cluster with createdb privileges. See docs/en/releases.md.
"""

import argparse
import json
import os
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx

HOST = "127.0.0.1"
ORIGIN = "https://127.0.0.1:63610"
EMAIL = "drill@mdhaps.local"


def run(*cmd, **kwargs):
    # The only password passed via argv is for a disposable, loopback-only admin.
    result = subprocess.run(cmd, check=False, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{Path(cmd[0]).name} exited with {result.returncode}")


def schema_head(site, env):
    # Import migration dependencies from the selected release, never the other export.
    heads = subprocess.check_output(
        [sys.executable, "-m", "alembic", "heads"], cwd=site / "core/api", env=env, text=True,
    ).strip().splitlines()
    if len(heads) != 1:
        raise RuntimeError("A single Alembic head is required for each release")
    return heads[0].split()[0]


def verify_schema(env, phase, expected):
    sql = """
        SELECT version_num, EXISTS (
            SELECT FROM pg_indexes WHERE schemaname = 'public' AND tablename = 'content'
            AND indexname = 'ix_content_editor_order'
        ), to_regprocedure('public.mdhaps_translation_fields(jsonb)') IS NOT NULL,
           to_regprocedure('public.mdhaps_same_translation(jsonb,jsonb)') IS NOT NULL,
           to_regprocedure('public.mdhaps_translation_parts(jsonb,jsonb,boolean)') IS NOT NULL,
           to_regclass('public.wordpress_jobs') IS NOT NULL,
           to_regclass('public.editorial_policy') IS NOT NULL, EXISTS (
                SELECT FROM information_schema.columns
                WHERE table_schema='public' AND table_name='editor_discussions' AND column_name='block_id'
           ), to_regclass('public.ix_tag_lookup') IS NOT NULL
        FROM public.alembic_version
    """
    result = subprocess.check_output(
        ["psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-d", env["PGDATABASE"], "-c", sql],
        env=env, text=True,
    ).strip()
    revision, *flags = result.split("|")
    if revision != expected or len(flags) != 8 or any(value not in ("t", "f") for value in flags):
        raise RuntimeError(f"{phase}: expected PostgreSQL revision {expected}, got {result!r}")
    indexed, projection, comparison, parts, jobs, policy, anchors, tags = flags
    if revision in ("025", "026", "027", "028", "029", "030", "031", "032"):
        if (tags == "t") != (revision == "032"):
            raise RuntimeError(f"{phase}: incorrect tag index for revision {revision}")
        if (indexed == "t") != (revision != "025"):
            raise RuntimeError(f"{phase}: incorrect editor order index for revision {revision}")
        if (projection == "t") != (revision in ("027", "028", "029", "030", "031", "032")):
            raise RuntimeError(f"{phase}: incorrect translation function for revision {revision}")
        if policy != anchors or (policy == "t") != (revision in ("031", "032")):
            raise RuntimeError(f"{phase}: incorrect editorial schema for revision {revision}")
        if (jobs == "t") != (revision in ("030", "031", "032")):
            raise RuntimeError(f"{phase}: incorrect WordPress job table for revision {revision}")
        if comparison != parts or (comparison == "t") != (revision in ("029", "030", "031", "032")):
            raise RuntimeError(f"{phase}: incorrect block comparison functions for revision {revision}")
    print(f"PostgreSQL {phase} revision {revision}, editor order index {indexed}, "
          f"translation function {projection}, block comparison {comparison}", flush=True)


@contextmanager
def services(site, env, work, phase):
    with ExitStack() as stack:
        processes = []
        for directory, port in (("core/api", 63611), ("core/admin", 63612), ("themes/default", 63613)):
            command = (
                [sys.executable, "-m", "uvicorn", "app.main:app", "--no-access-log",
                 "--host", HOST, "--port", str(port)]
                if directory == "core/api" else
                ["node", "node_modules/next/dist/bin/next", "start", "-H", HOST, "-p", str(port)]
            )
            log = stack.enter_context((work / f"{phase}-{port}.log").open("w"))
            process = stack.enter_context(subprocess.Popen(
                command, cwd=site / directory, env=env, stdout=log, stderr=subprocess.STDOUT,
            ))
            stack.callback(process.terminate)
            processes.append(process)
        limit = time.monotonic() + 120
        with httpx.Client(trust_env=False, timeout=5) as client:
            for port, path in ((63611, "/api/health/ready"), (63612, "/admin/login"), (63613, "/")):
                while time.monotonic() < limit and all(p.poll() is None for p in processes):
                    try:
                        if client.get(f"http://{HOST}:{port}{path}").status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(1)
                else:
                    raise RuntimeError(f"{phase} startup failed on port {port}")
        yield


def exercise(args, work, stack):
    for key in ("MEILISEARCH_TEST_URL", "REDIS_TEST_URL"):
        if urlsplit(os.environ[key]).hostname != HOST:
            raise ValueError(f"Set {key} to a dedicated loopback service")
    if os.environ.get("PGHOST") != HOST:
        raise ValueError("Set PGHOST to the loopback test cluster")
    for port in (63611, 63612, 63613):
        with socket.socket() as sock:
            sock.bind((HOST, port))
    old, new = args.previous.resolve(), args.candidate.resolve()
    if old == new:
        raise ValueError("Provide distinct release directories")
    for site in (old, new):
        for folder in ("core/api", "core/admin", "themes/default"):
            if any(p.name != ".env.example" for p in (site / folder).glob(".env*")):
                raise ValueError("Use clean release exports without local .env files")
    password = secrets.token_hex(20)
    slug = "release-" + secrets.token_hex(8)
    media = work / "offsite"
    media.mkdir()
    (media / ".mdhaps-offsite").touch()
    key = work / "key"
    env = {k: v for k, v in os.environ.items() if not k.startswith("MDHAPS_MONITOR_")}
    env.update(
        ENVIRONMENT="production", DEBUG="false", NODE_ENV="production",
        ADMIN_BASE_PATH="/admin", ALLOWED_HOSTS="127.0.0.1,localhost",
        ADMIN_ORIGINS=ORIGIN, CORS_ORIGINS=ORIGIN,
        SECRET_KEY=secrets.token_hex(32), JWT_SECRET_KEY=secrets.token_hex(32),
        REDIS_URL=env["REDIS_TEST_URL"], MEILISEARCH_URL=env["MEILISEARCH_TEST_URL"],
        SEARCH_ENABLED="true",
        MEILISEARCH_MASTER_KEY=env["MEILISEARCH_TEST_KEY"], CLICKHOUSE_HOST="",
        PLUGIN_HOST_URL="", OTEL_EXPORTER_OTLP_ENDPOINT="",
        MDHAPS_API_URL=f"http://{HOST}:63611/api", REVALIDATE_SECRET=secrets.token_hex(24),
        THEME_REVALIDATE_URL=f"http://{HOST}:63613/api/revalidate",
        MDHAPS_BACKUP_KEY_FILE=str(key), MDHAPS_OFFSITE_DIR=str(media),
        MDHAPS_MONITOR_EMAIL=EMAIL, MDHAPS_MONITOR_PASSWORD=password,
        MDHAPS_MONITOR_URL=ORIGIN, MDHAPS_MONITOR_CA_FILE=str(args.ca.resolve()),
    )
    env.pop("MDHAPS_TEST_DATABASE_URL", None)
    backup = [sys.executable, new / "core/api/scripts/backup.py", "--site-dir", old]

    def wait_for_index(client):
        # Wait for acknowledgement as well as visibility. Killing the process
        # between those two instants would leave an active lease in the backup.
        for _ in range(60):
            hits = client.get("/api/search", params={"q": slug, "content_type": "post"}).raise_for_status()
            pending = subprocess.check_output(
                ["psql", "-X", "-At", "-d", env["PGDATABASE"], "-c",
                 "select count(*) from sync_jobs where channel = 'search'"], text=True,
            ).strip()
            if pending == "0" and any(hit["slug"] == slug for hit in hits.json()["hits"]):
                return
            time.sleep(1)
        raise RuntimeError(f"Search not synchronized before upgrade. Jobs pending {pending}")

    def database(name):
        db = "mdhaps_drill_" + secrets.token_hex(8)
        env["PGDATABASE"] = db
        run("createdb", db)
        stack.callback(run, "dropdb", db)
        user = quote(env["PGUSER"], safe="")
        secret = quote(env["PGPASSWORD"], safe="")
        env["DATABASE_URL"] = f"postgresql+asyncpg://{user}:{secret}@{HOST}:{env['PGPORT']}/{db}"
        for setting in ("CONFIG_DIR", "UPLOADS_DIR", "PLUGINS_DIR", "BACKUPS_DIR"):
            folder = work / name / setting.lower()
            folder.mkdir(parents=True)
            env[setting] = str(folder)

    def archive(*cmd):
        run(*backup, "--plugins-dir", env["PLUGINS_DIR"], *cmd, env=env, cwd=old / "core/api")

    def monitor(*cmd):
        run(sys.executable, new / "deploy/operations/monitor.py", *cmd, env=env, cwd=work)

    def monitor_access(client):
        auth = client.post("/api/auth/login", json={"email": EMAIL, "password": password})
        token = auth.raise_for_status().json()["access_token"]
        response = client.post(
            "/api/api-keys", headers={"Authorization": f"Bearer {token}"},
            json={"name": "profile drill", "scopes": ["operations:read"]},
        ).raise_for_status()
        # A healthy run emits no incidents. Never forward test events externally.
        env.update(
            MDHAPS_MONITOR_API_KEY=response.json()["key"], MDHAPS_MONITOR_DISK=str(work),
            MDHAPS_MONITOR_BACKUP_MARKER=str(Path(env["CONFIG_DIR"]) / ".last-offsite-backup.json"),
            MDHAPS_MONITOR_STATE=str(work / "state.json"), MDHAPS_MONITOR_OWNER="drill",
            MDHAPS_MONITOR_ALERT_URL="https://127.0.0.1:1/disabled",
        )
        monitor("check")

    def init(site, *cmd):
        run(sys.executable, "app/db/init_db.py", *cmd, cwd=site / "core/api", env=env)

    def receipt(seed=False):
        if before not in ("028", "029", "030", "031", "032"):
            return
        sql = (
            "INSERT INTO imported_sources (source_key, fingerprint, content_id, created_at) "
            f"SELECT repeat('a',64),repeat('b',64),id,now() FROM content WHERE slug='{slug}'"
            if seed else
            "SELECT count(*) FROM imported_sources s JOIN content c ON s.content_id=c.id "
            f"WHERE c.slug='{slug}' AND s.source_key=repeat('a',64) AND s.fingerprint=repeat('b',64)"
        )
        result = subprocess.check_output(
            ["psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-d", env["PGDATABASE"], "-c", sql],
            env=env, text=True,
        ).strip()
        if not seed and result != "1":
            raise RuntimeError("Imported content receipt changed")

    def verify(client):
        receipt()
        response = client.get("/api/content/post/" + slug).raise_for_status()
        if response.json()["fields"]["title"] != slug:
            raise RuntimeError("lost content")
        for name in ("CONFIG_DIR", "UPLOADS_DIR", "PLUGINS_DIR"):
            if (Path(env[name]) / "sentinel.txt").read_text() != slug:
                raise RuntimeError(f"lost {name}")
        for path in ("/", "/admin/login", "/blog/" + slug):
            response = client.get(path).raise_for_status()
            if path.startswith("/blog/") and slug not in response.text:
                raise RuntimeError("missing rendered post")

    database("live")
    before, after = schema_head(old, env), schema_head(new, env)
    # A patch release may keep its predecessor's schema. Still exercise a real
    # code change, and keep the migration check mandatory for the legacy pair.
    source = (old / "package.json").read_text(encoding="utf-8")
    target = (new / "package.json").read_text(encoding="utf-8")
    if before == after and (before == "026" or json.loads(source)["version"] == json.loads(target)["version"]):
        raise RuntimeError("Expected an upgrade between distinct releases")
    if before == "028" and after == "028":
        print("Verifying a code upgrade without database revision changes", flush=True)
    archive("keygen", key)
    init(old, "--admin-email", EMAIL, "--admin-password", password)
    verify_schema(env, "installed", before)
    for name in ("CONFIG_DIR", "UPLOADS_DIR", "PLUGINS_DIR"):
        (Path(env[name]) / "sentinel.txt").write_text(slug)
    tls = ssl.create_default_context(cafile=str(args.ca))
    with httpx.Client(base_url=ORIGIN, trust_env=False, timeout=25, verify=tls,
                      headers={"Accept-Language": "en"}) as client:
        with services(old, env, work, "installed"):
            token = client.post("/api/auth/login", json={"email": EMAIL, "password": password}
                                ).raise_for_status().json()["access_token"]
            client.post("/api/content/post", headers={"Authorization": f"Bearer {token}"}, json={
                "slug": slug, "status": "published", "fields": {"title": slug, "body": "<p>Before</p>"},
            }).raise_for_status()
            receipt(seed=True)
            verify(client)
            wait_for_index(client)
        print("Previous release passed. Writers stopped.", flush=True)
        archive("create", "--label", "before-update")
        encrypted, = media.glob("*.enc")
        try:
            init(new)
            verify_schema(env, "upgraded", after)
            with services(new, env, work, "upgraded"):
                verify(client)
                monitor("accept")
                monitor_access(client)
                for path in ("/blog/" + slug + "-missing", "/ru/blog/" + slug + "-missing"):
                    if client.get(path).status_code != 404:
                        raise RuntimeError(f"incorrect HTTP status at {path}")
                monitor("peak", "--seconds", str(args.seconds), "--rps", str(args.rps),
                        "--p95-ms", str(args.p95_ms))
        finally:
            start = time.monotonic()
            database("restored")
            archive("restore", encrypted, "--yes", "--match-release", "--no-safety-backup")
            verify_schema(env, "restored", before)
            with services(old, env, work, "rollback"):
                verify(client)
                print(f"Previous release restored in {time.monotonic() - start:.3f}s. Sentinel intact.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("ca", type=Path)
    parser.add_argument("--rps", type=int, default=5)
    parser.add_argument("--seconds", type=int, default=20)
    parser.add_argument("--p95-ms", type=int, default=1000)
    with tempfile.TemporaryDirectory(prefix="mdhaps-profile-") as directory, ExitStack() as resources:
        exercise(parser.parse_args(), Path(directory), resources)
