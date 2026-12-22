"""Build or run one provisioned development installation, without inheriting controller settings."""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core/api"))
from app.services.fleet_ops import SERVICES, _env, _local, _read, _safe, _write  # noqa: E402


def prepare(site: Path):
    pnpm = shutil.which("pnpm")
    if not pnpm:
        raise RuntimeError("Node 24 and pnpm 8.15 are required")
    for args in (
        ["install", "--frozen-lockfile", "--ignore-scripts"],
        ["--filter", "@mdhaps/sdk", "build"],
        ["--filter", "@mdhaps/plugin-api", "build"],
        ["--filter", "@mdhaps/plugin-host", "build"],
    ):
        subprocess.run([pnpm, *args], cwd=site, env=dict(_env(), CI="1"), check=True)


def loopback(port: int):
    return f"http://127.0.0.1:{port}"


def run(site: Path, info: dict, redis: str | None, search: str | None):
    ports = info["ports"]
    folders = {
        "theme": site / "themes" / info["template"],
        "admin": site / "core/admin",
    }
    node = shutil.which("node")
    if not node or not (site / "core/plugin-host/dist/index.js").is_file():
        raise RuntimeError("Run prepare first")
    # Keep the actual runtime as the child process, even with npm's .cmd shims.
    if os.name == "nt" and Path(node).suffix.lower() in {".bat", ".cmd"}:
        node = subprocess.check_output(
            [node, "-p", "process.execPath"], env=_env(), text=True
        ).strip()
        if not Path(node).is_file() or Path(node).suffix.lower() != ".exe":
            raise RuntimeError("Cannot locate node.exe")
    for role in SERVICES:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", ports[role]))
    cfg = dotenv_values(site / "core/api/.env")
    api = loopback(ports["api"]) + "/api"
    theme = loopback(ports["theme"])
    env = _env()
    api_env = dict(env, FLEET_DIR="", PLUGIN_HOST_URL=loopback(ports["plugins"]))
    if redis:
        api_env["REDIS_URL"] = redis
    elif ":9/" in cfg.get("REDIS_URL", ""):
        raise RuntimeError("Use --redis-url with a dedicated Redis for this site")
    if search:
        api_env.update(
            SEARCH_ENABLED="true",
            MEILISEARCH_URL=search,
            MEILISEARCH_MASTER_KEY=os.environ.get("MEILISEARCH_MASTER_KEY", ""),
        )
    if info["template"] == "default":
        api_env["THEME_RUNTIME_URL"] = ""
        api_env["THEME_REVALIDATE_URL"] = theme + "/api/revalidate"
    else:
        api_env["THEME_REVALIDATE_URL"] = ""
        api_env["THEME_RUNTIME_URL"] = theme + "/api/theme-runtime"
    plugin_env = dict(
        env,
        MDHAPS_API_URL=api,
        PLUGIN_HOST_SECRET=cfg["PLUGIN_HOST_SECRET"],
        PLUGIN_HOST_PORT=str(ports["plugins"]),
        PLUGINS_DIR=str(site / "plugins"),
        PLUGIN_PYTHON=sys.executable,
        NODE_ENV="development",
    )
    processes = []

    def start(command: list[str], cwd: Path, environment: dict):
        processes.append(subprocess.Popen(command, cwd=cwd, env=environment))

    try:
        start([node, "dist/index.js"], site / "core/plugin-host", plugin_env)
        start(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(ports["api"]),
                "--no-access-log",
            ],
            site / "core/api",
            api_env,
        )
        for role, cwd in folders.items():
            web = dict(
                env,
                NEXT_PUBLIC_API_URL=_local(site.name, ports["api"]),
                MDHAPS_API_URL=api,
                NEXT_PUBLIC_SITE_URL=_local(site.name, ports["theme"]),
                NEXT_PUBLIC_ADMIN_URL=_local(site.name, ports["admin"]),
                NEXT_TELEMETRY_DISABLED="1",
            )
            if role == "theme":
                web["REVALIDATE_SECRET"] = cfg["REVALIDATE_SECRET"]
            start(
                [
                    node,
                    "node_modules/next/dist/bin/next",
                    "dev",
                    "--webpack",
                    "--hostname",
                    "127.0.0.1",
                    "--port",
                    str(ports[role]),
                ],
                cwd,
                web,
            )
            print(f"{role}: {_local(site.name, ports[role])}", flush=True)
        # Mark only this exact generation as running, once the dependencies
        # and all three web processes have actually started up.
        file = site / "instance.json"
        with httpx.Client(trust_env=False, timeout=35) as client:
            for attempt in range(60):
                if any(p.poll() is not None for p in processes):
                    raise RuntimeError("A site process exited during startup")
                try:
                    if all(
                        client.get(url).is_success
                        for url in (
                            api + "/health/editorial",
                            loopback(ports["plugins"]) + "/health",
                            loopback(ports["admin"]) + "/login",
                            theme + "/",
                        )
                    ):
                        if _read(file) == info and info.get("restart_required"):
                            _write(file, dict(info, restart_required=False))
                        print("Ready", flush=True)
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError(
                    "Check the API, dedicated Redis, plugins, admin and theme"
                )
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        raise RuntimeError("A site process stopped")
    except KeyboardInterrupt:
        pass
    finally:
        for proc in reversed(processes):
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "run"])
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--redis-url", help="Dedicated local Redis for the site")
    parser.add_argument(
        "--meilisearch-url",
        help="Dedicated local search server (key from MEILISEARCH_MASTER_KEY)",
    )
    args = parser.parse_args()
    site = args.site.resolve(strict=True)
    if os.name == "nt":
        site = Path(str(site)[0].upper() + str(site)[1:])
    info = _read(_safe(site / "instance.json"))
    if info["id"] != site.name or info["template"] not in {"studio", "default"}:
        parser.error("Invalid installation")
    if args.action == "prepare":
        prepare(site)
    else:
        run(site, info, args.redis_url, args.meilisearch_url)


if __name__ == "__main__":
    main()
