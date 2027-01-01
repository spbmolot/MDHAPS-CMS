"""Exercise real WebKit cookie handling and publication on an isolated Windows runner."""

import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

import e2e

sys.path.insert(0, str(e2e.ROOT / "tests/compatibility"))
from installation import cache, local_env  # noqa: E402

SPECS = ("browser-session.spec.ts", "publication.spec.ts", "publish.spec.ts")
API = "http://127.0.0.1:8020"
ADMIN = "http://127.0.0.1:3011"
SITE = "http://127.0.0.1:3010"


def environment(work, redis):
    # Keep service credentials in child environments, out of arguments and CI logs.
    return {
        **local_env(),
        **{key: secrets.token_urlsafe(36) for key in (
            "SECRET_KEY", "JWT_SECRET_KEY", "PLUGIN_HOST_SECRET", "REVALIDATE_SECRET", "E2E_ADMIN_PASSWORD"
        )},
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
        "CI": "true",
        "E2E_BROWSER": "webkit",
        "E2E_ADMIN_EMAIL": "webkit@example.org",
        "E2E_ADMIN_URL": ADMIN,
        "E2E_SITE_URL": SITE,
        "E2E_API_URL": API,
        "DATABASE_URL": "sqlite+aiosqlite:///" + (work / "site.db").as_posix(),
        "CONFIG_DIR": str(work / "config"),
        "UPLOADS_DIR": str(work / "uploads"),
        "BACKUPS_DIR": str(work / "backups"),
        "REDIS_URL": redis,
        "SEARCH_ENABLED": "false",
        "CLICKHOUSE_HOST": "",
        "ENVIRONMENT": "development",
        "ADMIN_ORIGINS": ADMIN,
        "CORS_ORIGINS": ADMIN + "," + SITE,
        "APPEARANCE_ORIGINS": SITE,
        "THEME_REVALIDATE_URL": SITE + "/api/revalidate",
        "NEXT_PUBLIC_API_URL": API,
        "NEXT_PUBLIC_SITE_URL": SITE,
        "NEXT_PUBLIC_ADMIN_URL": ADMIN,
        "MDHAPS_API_URL": API + "/api",
        "PLUGIN_HOST_URL": "http://127.0.0.1:8030",
        "PLUGINS_DIR": str(e2e.ROOT / "examples/plugins"),
        "PLUGIN_PYTHON": sys.executable,
    }


def main():
    with tempfile.TemporaryDirectory(prefix="mdhaps-webkit-") as directory, cache(True) as redis:
        env = environment(Path(directory), redis)
        init = subprocess.run(
            [sys.executable, "-c",
             "import asyncio,os; from app.db.init_db import init_database; "
             "asyncio.run(init_database(os.environ['DATABASE_URL'], os.environ['E2E_ADMIN_EMAIL'], "
             "os.environ['E2E_ADMIN_PASSWORD']))"],
            cwd=e2e.ROOT / "core/api",
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if init.returncode:
            sys.exit("WebKit test database initialization failed.")
        return e2e.main(specs=SPECS, env=env)


if __name__ == "__main__":
    sys.exit(main())
