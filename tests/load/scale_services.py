"""Run real search and analytics services solely for a disposable scale lab."""
import os
import re
import secrets
import socket
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import httpx
from lab import API_DIR, HOST, stop


@contextmanager
def services(env, native: Path | None = None):
    url = urlsplit(env["DATABASE_URL"])
    if url.hostname != HOST or not url.path.startswith("/mdhaps_scale_"):
        raise ValueError("Expected a disposable scale database")
    with ExitStack() as resources:

        def container(image, port, **options):
            process_env = dict(os.environ, **options)
            cid = subprocess.check_output(
                [
                    "docker",
                    "run",
                    "--detach",
                    "-p",
                    f"{HOST}::{port}",
                    *(arg for name in options for arg in ("-e", name)),
                    image,
                ],
                text=True,
                env=process_env,
            ).strip()
            if not re.fullmatch("[a-f0-9]{64}", cid):
                raise RuntimeError("Unexpected Docker identifier")
            resources.callback(
                subprocess.run,
                ["docker", "rm", "-fv", cid],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            address = subprocess.check_output(
                ["docker", "port", cid, str(port)], text=True
            )
            host, public_port = address.strip().rsplit(":", 1)
            if host != HOST:
                raise RuntimeError("Expected private container")
            return str(int(public_port))

        key, password = secrets.token_hex(32), secrets.token_hex(32)
        if native is None:
            meili = container(
                "getmeili/meilisearch:v1.13.3",
                7700,
                MEILI_MASTER_KEY=key,
                MEILI_NO_ANALYTICS="true",
                MEILI_MAX_INDEXING_MEMORY="1600MiB",
            )
        else:
            from scale_stack import private_folder, start

            binary = native.resolve(strict=True)
            version = subprocess.check_output([str(binary), "--version"], text=True)
            if version.strip() != "meilisearch 1.13.3":
                raise ValueError("Expected Meilisearch 1.13.3")
            work = Path(
                resources.enter_context(TemporaryDirectory(prefix="mdhaps-search-"))
            )
            private_folder(work)
            with socket.socket() as probe:
                probe.bind((HOST, 0))
                meili = str(probe.getsockname()[1])
            process = start(
                work,
                "meili",
                [
                    str(binary),
                    "--http-addr",
                    f"{HOST}:{meili}",
                    "--max-indexing-memory",
                    "6GiB",
                    "--max-indexing-threads",
                    "12",
                    "--no-analytics",
                ],
                work,
                dict(env, MEILI_MASTER_KEY=key),
            )
            resources.callback(stop, process)
        ch = container(
            "clickhouse/clickhouse-server:24.8",
            8123,
            CLICKHOUSE_USER="mdhaps",
            CLICKHOUSE_PASSWORD=password,
        )
        with httpx.Client(trust_env=False, timeout=3) as client:
            for _ in range(120):
                if native and process.poll() is not None:
                    raise RuntimeError("Native Meilisearch exited")
                try:
                    if (
                        client.get(f"http://{HOST}:{meili}/health").is_success
                        and client.get(f"http://{HOST}:{ch}/ping").is_success
                    ):
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("Search or analytics failed to start")
        yield dict(
            env,
            SEARCH_ENABLED="true",
            MEILISEARCH_URL=f"http://{HOST}:{meili}",
            MEILISEARCH_MASTER_KEY=key,
            MEILISEARCH_REINDEX_TIMEOUT_SECONDS="900",
            CLICKHOUSE_HOST=HOST,
            CLICKHOUSE_USER="mdhaps",
            CLICKHOUSE_PORT=ch,
            CLICKHOUSE_PASSWORD=password,
            CLICKHOUSE_DATABASE="mdhaps_scale",
        )


def rebuild(env):
    # Larger batches keep full index builds practical on ten locales.
    subprocess.run(
        [
            sys.executable,
            "-u",
            "-c",
            """
import asyncio
from scripts.reindex_search import get_settings, init_meilisearch, reindex, close_db
async def run():
    await init_meilisearch(get_settings())
    try:
        total = await reindex("post", batch_size=2500)
        print("Indexed source materials", total)
    finally:
        await close_db()
asyncio.run(run())
""",
        ],
        cwd=API_DIR,
        # The shortened crash-recovery lease is for the timed worker outage
        # only. Give bulk JSON conversion the normal production lease.
        env=dict(env, SYNC_LEASE_SECONDS="120"),
        check=True,
    )
