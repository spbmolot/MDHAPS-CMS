"""Start the built API in an isolated network and exercise the actual health command."""

import json
import os
import secrets
import subprocess
import sys
import time
from contextlib import ExitStack


def docker(*args, check=True, **env):
    return subprocess.run(
        ["docker", *args], env={**os.environ, **env}, check=check, capture_output=True, text=True
    )


def wait_for(container, *args, expected=0, seconds=420):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = docker("exec", container, *args, check=False)
        if result.returncode == expected:
            return result.stdout
        time.sleep(1)
    raise RuntimeError(f"Probe did not reach {expected}: {result.stdout[-160:]} {result.stderr[-160:]}")


def main(image):
    network = "mdhaps-test-" + secrets.token_hex(6)
    password = secrets.token_hex(24)
    with ExitStack() as cleanup:
        docker("network", "create", "--internal", network)
        cleanup.callback(docker, "network", "rm", network, check=False)

        def start(name, source, **env):
            container = docker(
                "run", "--detach", "--network", network, "--network-alias", name,
                *(arg for key in env for arg in ("-e", key)), source, **env
            ).stdout.strip()
            cleanup.callback(docker, "rm", "-fv", container, check=False)
            return container

        db = start("db", "postgres:16-alpine", POSTGRES_PASSWORD=password,
                   POSTGRES_INITDB_ARGS="--no-sync")
        wait_for(db, "pg_isready", "-h", "127.0.0.1", "-U", "postgres")
        print("Database ready", flush=True)
        api = start(
            "api", image, API_PORT="8055", SECRET_KEY=secrets.token_hex(32),
            JWT_SECRET_KEY=secrets.token_hex(32), REDIS_URL="redis://127.0.0.1:6379/0",
            DATABASE_URL=f"postgresql+asyncpg://postgres:{password}@db/postgres",
        )
        probe = json.loads(docker(
            "inspect", "--format", "{{json .Config.Healthcheck.Test}}", api
        ).stdout)
        if probe[0] != "CMD":
            raise RuntimeError("Expected exec-form health check")
        try:
            wait_for(api, *probe[1:])
            print("Image ready on configured port", flush=True)
            status = json.loads(docker(
                "exec", api, "bash", "-ec",
                "exec 3<>/dev/tcp/127.0.0.1/8055; "
                "printf 'GET /api/health HTTP/1.0\\r\\nHost: 127.0.0.1\\r\\n\\r\\n' >&3; "
                "while read -rt 10 header; do [[ $header == $'\\r' ]] && break; done <&3; "
                "cat <&3"
            ).stdout)
            if status["environment"] != "production" or status["database"] != "healthy":
                raise RuntimeError("Wrong environment or unavailable database")
            docker("stop", "--time", "5", db)
            failed = wait_for(api, *probe[1:], expected=1)
            if "HTTP 503" not in failed:
                raise RuntimeError("Container health did not reflect HTTP 503")
            print("HTTP 503 detected, restarting database", flush=True)
            docker("start", db)
            wait_for(api, *probe[1:])
            print("Verified production API readiness 200 -> 503 -> 200")
        except Exception:
            output = docker("logs", "--tail", "30", api, check=False)
            print((output.stdout + output.stderr).replace(password, "***"), file=sys.stderr)
            raise


if __name__ == "__main__":
    main(sys.argv[1])
