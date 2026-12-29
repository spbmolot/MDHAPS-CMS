"""Read a trusted Fleet archive from stdin, test it in isolation, emit one JSON receipt.

Run with the recovery host's installed API dependencies and PostgreSQL tools.
Nothing in api.env or plugins/ is ever loaded as an executable or as a setting.
"""

import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import chdir, contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

INSTALLERS = Path(__file__).resolve().parent
API = INSTALLERS.parents[1] / "core/api"


def require(value):
    if not value:
        raise ValueError("Recovery mismatch")


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run(*args, **kwargs):
    subprocess.run(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=120,
        check=True,
        **kwargs,
    )


@contextmanager
def database(work, kind):
    if kind == "sqlite":
        yield "sqlite+aiosqlite:///" + (work / "restored.db").as_posix()
        return
    require(kind == "postgresql")
    cluster = work / "postgres"
    password = secrets.token_hex(32)
    admin = secrets.token_hex(32)
    passwd = work / "init.pass"
    passwd.write_text(admin + "\n", encoding="ascii")
    try:
        run(
            "initdb",
            "-D",
            cluster,
            "--no-locale",
            "--encoding=UTF8",
            "--auth=scram-sha-256",
            "--username=postgres",
            "--pwfile=" + str(passwd),
            stdin=subprocess.DEVNULL,
        )
    finally:
        passwd.unlink()
    local_port = str(port())
    # No existing service, database or role can be targeted by this restore.
    options = "-h 127.0.0.1 -p " + local_port + " -c jit=off"
    if os.name != "nt":
        options += " -c unix_socket_directories=''"
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        run(
            "pg_ctl",
            "-D",
            cluster,
            "-l",
            work / "pg.log",
            "-o",
            options,
            "-w",
            "start",
            creationflags=flags,
        )
        # pg_restore runs with no cluster privileges. Never accept a DSN from the archive.
        run(
            "psql",
            "-X",
            "-q",
            "-w",
            "-v",
            "ON_ERROR_STOP=1",
            "-h",
            "127.0.0.1",
            "-p",
            local_port,
            "-U",
            "postgres",
            "-d",
            "postgres",
            env={**os.environ, "PGPASSWORD": admin},
            input=(
                f"CREATE ROLE drill LOGIN PASSWORD '{password}';\n"
                "CREATE DATABASE drill OWNER drill;\n"
            ).encode(),
        )
        yield f"postgresql+asyncpg://drill:{password}@127.0.0.1:{local_port}/drill"
    finally:
        if (cluster / "postmaster.pid").exists():
            run("pg_ctl", "-D", cluster, "-m", "fast", "-w", "stop", creationflags=flags)


@contextmanager
def search(work, enabled):
    if not enabled:
        yield
        return
    import httpx

    url = "http://127.0.0.1:" + str(port())
    key = secrets.token_hex(32)
    # Never reindex a customer's live engine. Fail closed if the binary isn't installed.
    process = subprocess.Popen(
        [
            "meilisearch",
            "--db-path",
            str(work / "search"),
            "--http-addr",
            url[7:],
            "--no-analytics",
        ],
        cwd=work,
        env={**os.environ, "MEILI_MASTER_KEY": key},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        with httpx.Client(
            trust_env=False, timeout=1, headers={"Authorization": "Bearer " + key}
        ) as c:
            for _ in range(120):
                require(process.poll() is None)
                try:
                    if c.get(url + "/indexes").raise_for_status().json()["total"] == 0:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.25)
            else:
                raise TimeoutError("Search service failed")
        os.environ.update(MEILISEARCH_URL=url, MEILISEARCH_MASTER_KEY=key)
        yield
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def files(root):
    result = {}
    for name in ("uploads", "config", "plugins"):
        for path in (root / name).rglob("*"):
            if path.is_file():
                with path.open("rb") as source:
                    result[path.relative_to(root)] = hashlib.file_digest(
                        source, "sha256"
                    ).hexdigest()
    return result


def settings_from_archive(directory, kind):
    from dotenv import dotenv_values
    from sqlalchemy.engine import make_url

    # Read only for validation. Do not interpolate environment variables.
    raw = dotenv_values(directory / "api.env", interpolate=False)
    env = {key.upper(): value for key, value in raw.items()}
    require(len(env) == len(raw))
    for name in ("SECRET_KEY", "JWT_SECRET_KEY"):
        require(len(env.get(name) or "") >= 32)
    require(make_url(env["DATABASE_URL"]).get_backend_name() == kind)
    for name in ("site-settings.json", "theme-settings.json", "content-types.json"):
        path = directory / "config" / name
        if path.is_file():
            require(isinstance(json.loads(path.read_text("utf-8")), dict))
    value = (env.get("SEARCH_ENABLED", "true") or "").lower()
    require(value in {"true", "1", "yes", "on", "false", "0", "no", "off"})
    return value in {"true", "1", "yes", "on"}


def exercise(work, archive):
    from scripts import backup

    with backup._open_backup(None, archive, verify=True) as (manifest, extracted):
        require(manifest["format"] == backup.FORMAT and manifest["revision"])
        require(json.loads((extracted / "manifest.json").read_bytes()) == manifest)
        engine = manifest["database"]
        enabled = settings_from_archive(extracted, engine)
        previous = files(extracted)
    with database(work, engine) as url, search(work, enabled):
        os.environ.update(
            DATABASE_URL=url,
            UPLOADS_DIR=str(work / "uploads"),
            CONFIG_DIR=str(work / "config"),
            BACKUPS_DIR=str(work / "backups"),
            SECRET_KEY=secrets.token_hex(32),
            JWT_SECRET_KEY=secrets.token_hex(32),
            REDIS_URL="redis://127.0.0.1:9/0?socket_connect_timeout=0.05",
            SEARCH_ENABLED=str(enabled),
            ENVIRONMENT="development",
        )
        from fleet_recovery_probes import probe

        from app.config import get_settings
        from app.db.init_db import create_tables

        settings = get_settings()
        require(settings.database_url == url and settings.search_enabled is enabled)
        backup.restore_backup(
            settings,
            archive,
            None,
            plugins_dir=work / "plugins",
            expected_revision=manifest["revision"],
        )
        require(files(work) == previous)
        # Run current release migrations only on the throwaway copy.
        asyncio.run(create_tables(url))
        checks = asyncio.run(probe(settings))
    return {"database": engine, "revision": manifest["revision"], "checks": checks}


def main():
    # Permit the worker to be run directly on an independent host as well as by Fleet.
    sys.path[:0] = [str(API), str(INSTALLERS)]
    from app.services.fleet_ops import _env

    env = _env()
    os.environ.clear()
    os.environ.update(env)
    with tempfile.TemporaryDirectory(prefix="fleet-restore-") as folder, chdir(folder):
        work = Path(folder).resolve()
        if os.name == "nt":
            user = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
            sid = re.search(rb"S-1-[0-9-]+", user).group().decode("ascii")
            run("icacls", work, "/inheritance:r", "/grant:r", "*" + sid + ":(OI)(CI)F")
        # Internal backup staging directories belong to this private workspace.
        tempfile.tempdir = str(work)
        archive = work / "archive.tar.gz"
        with archive.open("xb") as copy:
            shutil.copyfileobj(sys.stdin.buffer, copy, length=1024 * 1024)
        with archive.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return {"sha256": digest, **exercise(work, archive)}


if __name__ == "__main__":
    try:
        # An external runner must not forward customer fields from application logs.
        with (
            open(os.devnull, "w", encoding="utf-8") as sink,
            redirect_stdout(sink),
            redirect_stderr(sink),
        ):
            record = main()
    except Exception:
        sys.exit("Fleet recovery failed")
    print(json.dumps(record))
