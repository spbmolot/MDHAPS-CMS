"""Run a reproducible 100k / ten-language release rehearsal on a new stack."""
import argparse
import asyncio
import hashlib
import json
import platform
import subprocess
import sys
from contextlib import AsyncExitStack, ExitStack
from pathlib import Path
from time import monotonic

import psutil

from lab import API_DIR, HOST, origin, stop
from scale_stack import EDITOR_PORTS, Servers, ready, stack, start as spawn
from scale_scenario import (
    VISITOR_KEEPALIVE_S,
    Phase,
    initialize,
    make_clients,
    now,
    session,
    wait_audit,
)


def write(path, data):
    tmp = path.with_suffix(".tmp")
    payload = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    tmp.write_bytes(payload)
    tmp.replace(path)
    return hashlib.sha256(payload).hexdigest()


async def editorial_pool(resources, service):
    """Two foreground API processes share PostgreSQL and Redis. Keep SEO on one owner."""
    import socket

    urls = []
    service.editors = []
    for port in EDITOR_PORTS:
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
    digest = write(out / "preflight-2.0.0.json", report)
    return report["status"], digest


async def perform(service, password, size, action, out, *, mixed=False):
    from scale_mixed import MixedPhase, READERS, search_totals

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
            api_processes=1 + service.render_workers,
            render_workers=service.render_workers,
            render_listener_workers=[workers for _, workers in service.listeners],
            render_pool=8 if service.render_workers else 0,
            render_overflow=2 if service.render_workers else 0,
            sync_workers=1,
            db_pool=20,
            db_overflow=10,
            database_bytes=await db.fetchval(
                "select pg_database_size(current_database())"
            ),
            posts=await db.fetchval(
                "select count(*) from content where content_type_id='post'"
            ),
            translations=await db.fetchval("select count(*) from content_translations"),
            languages=await db.fetchval("select count(*) from locales where is_active"),
            search=mixed,
            analytics=mixed,
        )
        print(json.dumps(meta), flush=True)
        if (meta["posts"], meta["languages"]) != (size, 10):
            raise RuntimeError("Incomplete data")
        if action == "full":
            meta["public_read_locales"] = []
        if mixed:
            # The API can serve traffic before its analytics writer is ready.
            # Check the real schema through the API before collecting baselines.
            analytics = (
                (await owner.get("/api/analytics/realtime", timeout=60))
                .raise_for_status()
                .json()
            )
            if analytics.get("enabled") is not True:
                raise RuntimeError("Analytics did not start")
            meta["search_documents"] = await search_totals(service.env, db)
            meta["readers"] = list(READERS)
            meta["view_ids"] = True
            meta["themes"] = ["default", "studio"]
            meta["search_interval_s"] = 2
            meta["worker_outage"] = True
            meta["launch_s"] = []
            for _ in range(2):
                start = monotonic()
                report = (
                    (await owner.get("/api/launch", timeout=180))
                    .raise_for_status()
                    .json()
                )
                if not report["items"]:
                    raise RuntimeError("Launch check was empty")
                meta["launch_s"].append(round(monotonic() - start, 3))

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
            status, digest = await asyncio.to_thread(forecast, service, out)
            meta["target_2_forecast"] = status
            meta["evidence_sha256"] = {"preflight-2.0.0.json": digest}
        meta.update(
            initial_versions=await db.fetchval("select count(*) from content_versions"),
            initial_leads=await db.fetchval("select count(*) from form_leads"),
        )
        origins = await editorial_pool(resources, service)
        meta.update(
            api_processes=1 + len(origins) + service.render_workers,
            editor_processes=len(origins),
            editor_pool=12,
            editor_overflow=6,
            cycle_s=8,
            publication_every=4,
            form_interval_s=10,
            reader_interval_s=[1, 8, 8] if mixed else 1,
            visitor_keepalive_s=VISITOR_KEEPALIVE_S,
        )
        clients = await make_clients(resources, db, size, concurrency[-1], origins)
        result = dict(meta=meta, profile=action, runs=[])
        for editors in concurrency:
            for repeat in range(1, 4 if full or mixed else 2):
                phase = (MixedPhase if mixed else Phase)(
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
    parser.add_argument(
        "--mixed",
        action="store_true",
        help="Include Studio, Meilisearch and ClickHouse",
    )
    parser.add_argument(
        "--meili-binary",
        type=Path,
        help="Trusted local Meilisearch 1.13.3 executable for --mixed",
    )
    parser.add_argument(
        "--render-workers",
        type=int,
        choices=[0, 1, 2],
        default=0,
        help="Optional loopback API workers for Next.js server requests only",
    )
    args = parser.parse_args()
    if args.render_workers and not args.mixed:
        parser.error("--render-workers needs --mixed")
    if args.meili_binary and not args.mixed:
        parser.error("--meili-binary needs --mixed")
    if not 100 <= args.size <= 100000 or (
        args.profile == "full" and args.size != 100000
    ):
        parser.error(
            "A full run requires exactly 100000 posts. Quick supports 100 to 100000."
        )
    args.output.mkdir(parents=True, exist_ok=False)
    with stack(args.size, mixed=args.mixed, render_workers=args.render_workers) as (
        folder,
        env,
        admin,
    ), ExitStack() as resources:
        if args.mixed:
            from scale_mixed import add_page, studio
            from scale_services import rebuild, services

            env = resources.enter_context(services(env, args.meili_binary))

            async def prepare():
                conn = await Servers(folder, env).connect()
                try:
                    await add_page(conn)
                finally:
                    await conn.close()

            asyncio.run(prepare())
            rebuild(env)
        service = Servers(folder, env, render_workers=args.render_workers)
        if args.mixed:
            resources.enter_context(
                studio(folder, env, render_origin=service.studio_render_origin)
            )
        with service.running() as servers:
            result = asyncio.run(
                perform(
                    servers,
                    admin,
                    args.size,
                    args.profile,
                    args.output,
                    mixed=args.mixed,
                )
            )
            if args.profile == "full":
                from scale_read import check_public

                samples = asyncio.run(check_public())
                digest = write(args.output / "public-read.json", samples)
                result["meta"]["evidence_sha256"]["public-read.json"] = digest
                # Until every final read passes, even the six-trial checkpoint
                # is incomplete evidence for a separate scale_gate invocation.
                result["meta"]["public_read_locales"] = [r["locale"] for r in samples]
                write(args.output / "full.json", result)
    from scale_gate import evaluate_bundle

    verdict = evaluate_bundle(
        result,
        args.output,
        strict=args.profile == "full",
        require_mixed=args.mixed and args.profile == "full",
    )
    write(args.output / "verdict.json", verdict)
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
