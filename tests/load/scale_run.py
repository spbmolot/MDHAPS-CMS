"""Run a reproducible 100k / ten-language release rehearsal on a new stack."""
import argparse
import asyncio
import json
import platform
import subprocess
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from time import monotonic

import psutil

from lab import API_DIR, HOST, origin, stop
from scale_stack import Servers, ready, stack, start as spawn
from scale_scenario import Phase, initialize, make_clients, now, session, wait_audit


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    tmp.replace(path)


async def editorial_pool(resources, service):
    """Two foreground API processes share PostgreSQL and Redis. Keep SEO on one owner."""
    import socket

    urls = []
    service.editors = []
    for port in (65392, 65393):
        with socket.socket() as probe:
            probe.bind((HOST, port))
        proc = spawn(
            service.folder,
            "edit-" + str(port),
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                HOST,
                "--port",
                str(port),
                "--no-access-log",
                "--log-level",
                "warning",
                "--timeout-keep-alive",
                "30",
            ],
            API_DIR,
            dict(service.env, DB_POOL_SIZE="12", DB_POOL_MAX_OVERFLOW="6"),
        )
        resources.callback(stop, proc)
        service.editors.append(proc)
        urls.append(origin(port))
    await asyncio.gather(
        *(
            ready(url + "/api/health", proc)
            for url, proc in zip(urls, service.editors, strict=True)
        )
    )
    return urls


def forecast(service, out):
    # The inspection reads the isolated lab connection, never the caller's .env.
    check = subprocess.run(
        [sys.executable, "-B", "-m", "scripts.upgrade_preflight", "--target", "2.0.0"],
        cwd=API_DIR,
        env=service.env,
        stdout=subprocess.PIPE,
        timeout=600,
    )
    if check.returncode not in (0, 2):
        raise RuntimeError("Unable to inspect large catalogue")
    report = json.loads(check.stdout)
    write(out / "preflight-2.0.0.json", report)
    return report["status"]


async def perform(service, password, size, action, out):
    out.mkdir(exist_ok=True, parents=True)
    async with AsyncExitStack() as resources:
        db = await service.connect()
        resources.push_async_callback(db.close)
        owner = await resources.enter_async_context(session())
        await initialize(owner, password)
        version = await db.fetchval("show server_version")
        meta = dict(
            started=now(),
            system=platform.platform(),
            cpu=platform.processor() or platform.machine(),
            logical_cpu=psutil.cpu_count(),
            memory_gib=round(psutil.virtual_memory().total / 2**30, 1),
            python=platform.python_version(),
            node=subprocess.check_output(["node", "--version"], text=True).strip(),
            postgresql=version,
            redis="7-alpine",
            api_processes=1,
            sync_workers=1,
            db_pool=20,
            db_overflow=10,
            database_bytes=await db.fetchval(
                "select pg_database_size(current_database())"
            ),
            posts=await db.fetchval("select count(*) from content"),
            translations=await db.fetchval("select count(*) from content_translations"),
            languages=await db.fetchval("select count(*) from locales where is_active"),
            search=False,
            analytics=False,
        )
        print(json.dumps(meta), flush=True)
        if (meta["posts"], meta["languages"]) != (size, 10):
            raise RuntimeError("Incomplete data")
        start = monotonic()
        audit = await wait_audit(owner, 1800, verbose=True)
        print("Audit ready", audit, flush=True)
        if action == "warm" or not (out / "warm.json").is_file():
            write(
                out / "warm.json",
                dict(meta=meta, audit=audit, elapsed_s=round(monotonic() - start, 2)),
            )
        if action == "warm":
            return
        full = action == "full"
        concurrency = (32, 64) if size >= 1280 else (max(1, min(8, size // 20)),)
        if full:
            meta["target_2_forecast"] = await asyncio.to_thread(forecast, service, out)
        meta.update(
            initial_versions=await db.fetchval("select count(*) from content_versions"),
            initial_leads=await db.fetchval("select count(*) from form_leads"),
        )
        origins = await editorial_pool(resources, service)
        meta.update(
            api_processes=1 + len(origins),
            editor_processes=len(origins),
            editor_pool=12,
            editor_overflow=6,
            cycle_s=8,
            publication_every=4,
            form_interval_s=10,
            reader_interval_s=1,
        )
        clients = await make_clients(resources, db, size, concurrency[-1], origins)
        result = dict(meta=meta, profile=action, runs=[])
        for editors in concurrency:
            for repeat in range(1, 4 if full else 2):
                phase = Phase(
                    service,
                    db,
                    owner,
                    clients[:editors],
                    size,
                    1800 if full else 120,
                    repeat,
                )

                def checkpoint(sample):
                    write(
                        out / (action + "-progress.json"),
                        dict(
                            profile=action,
                            meta=meta,
                            completed=len(result["runs"]),
                            current=sample,
                        ),
                    )

                phase.checkpoint = checkpoint
                run = await phase.execute()
                result["runs"].append(run)
                write(out / (action + ".json"), result)
                checkpoint(None)
                print("Completed", editors, repeat, json.dumps(run), flush=True)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["quick", "full"], default="quick")
    parser.add_argument("--size", type=int, default=100000)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 100 <= args.size <= 100000 or (
        args.profile == "full" and args.size != 100000
    ):
        parser.error(
            "A full run requires exactly 100000 posts. Quick supports 100 to 100000."
        )
    args.output.mkdir(parents=True, exist_ok=False)
    with stack(args.size) as (folder, env, admin):
        with Servers(folder, env).running() as servers:
            result = asyncio.run(
                perform(servers, admin, args.size, args.profile, args.output)
            )
            if args.profile == "full":
                from scale_read import check_public

                write(args.output / "public-read.json", asyncio.run(check_public()))
    from scale_gate import evaluate

    verdict = evaluate(result, strict=args.profile == "full")
    write(args.output / "verdict.json", verdict)
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
