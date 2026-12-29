"""End-to-end WordPress transfer drill. See tests/load/wordpress.md for the scope."""
import argparse
import asyncio
import csv
import io
import json
import multiprocessing
import os
import secrets
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import httpx

from wordpress_baseline import snapshot
from wordpress_lab import API, SITE, source

BASE = "/api/transfer/wordpress/jobs"
EMAIL = "lab@mdhaps.test"


def check(value, message):
    if not value:
        raise RuntimeError(message)


class Transfer:
    """Drive the HTTP API; run one real worker batch at a time for precise failure injection."""

    def __init__(self, client, fixture, metrics):
        self.client = client
        self.fixture = fixture
        self.metrics = metrics
        self.job = metrics.get("job", "")
        self.cache = None
        self.prefix = BASE + "/" + self.job

    async def request(self, method, path, **kwargs):
        response = await self.client.request(method, path, **kwargs)
        if not response.is_success:
            detail = response.json().get("detail", "")
            raise RuntimeError(f"{method} {path}: HTTP {response.status_code} ({detail!s:.90})")
        return response

    async def post(self, path, **body):
        return (await self.request("POST", path, json=body)).json()

    async def stage(self):
        data = await self.post(
            "/api/transfer/domain/challenge", site=SITE, method="wordpress", rights=True
        )
        self.fixture.publish(data["value"])
        proof = await self.post(f"/api/transfer/domain/{data['id']}/verify")
        if not self.metrics["proofs"]:
            check(proof["detected"] == "wordpress", "Source not detected")
        self.metrics["proofs"] += 1
        return data["id"]

    async def action(self, name, **args):
        return await self.post(self.prefix + "/" + name, confirm=True, **args)

    async def phase(self, name):
        state = await self.status()
        if not state["proof_valid"]:
            return await self.action(name, stage_id=await self.stage())
        return await self.action(name)

    async def status(self):
        return (await self.request("GET", self.prefix)).json()

    async def batch(self, job):
        from app.services import wp_jobs

        if self.cache is None:
            self.cache = wp_jobs.RunCache()
        return await wp_jobs.process_batch(self.job, job["generation"], self.cache)

    async def start(self):
        state = await self.post(
            BASE,
            stage_id=await self.stage(),
            wp_type="both",
            media=True,
            batch_size=50,
            confirm=True,
        )
        self.job = self.metrics["job"] = state["id"]
        self.prefix = BASE + "/" + self.job
        # Lose a response after proof and robots, not at the ownership endpoint.
        check(await self.batch(state), "No next page after the first 50 posts")
        checkpoint = await self.status()
        check(checkpoint["processed"] == 50, "First page not checkpointed")
        self.fixture.fail_at = self.fixture.requests + 3
        await self.batch(checkpoint)
        failed = await self.status()
        check(
            failed["status"] == "paused"
            and failed["processed"] == checkpoint["processed"]
            and failed["error"] == "source_unavailable",
            f"Lost checkpoint: {failed['status']} {failed['error']}",
        )
        self.metrics["checkpoint"] = failed["processed"]
        print("Connection interrupted after first commit. Restarting the worker.", flush=True)

    async def recover(self):
        checkpoint = self.metrics["checkpoint"]
        saved = await self.status()
        check(saved["processed"] == checkpoint, "Server restart lost progress")
        # After resuming, a revoked marker must block even a single new REST page.
        self.fixture.revoke()
        calls = self.fixture.requests
        resumed = await self.action("resume")
        await self.batch(resumed)
        failed = await self.status()
        check(
            failed["status"] == "paused"
            and failed["error"] == "proof_failed"
            and failed["processed"] == checkpoint
            and self.fixture.requests == calls + 1,
            f"Revocation did not stop at proof: {failed['error']}",
        )
        renewed = await self.action("resume", stage_id=await self.stage())
        paused = await self.action("pause")
        check(paused["status"] == "paused", "Pause did not stop the job")
        calls = self.fixture.requests
        check(
            not await self.batch(renewed) and self.fixture.requests == calls,
            "Stale lease read source",
        )
        print("Marker revoked, then renewed. Old lease rejected after pause.", flush=True)
        return await self.action("resume")

    async def advance(self, state, target):
        phase = state["phase"]
        start = time.monotonic()
        self.cache = None
        steps = retries = 0
        while True:
            while await self.batch(state):
                retries = 0
                steps += 1
                if steps % 20 == 0:
                    print(f"{phase}: {steps} batches in {time.monotonic()-start:.1f}s", flush=True)
            state = await self.status()
            if state["status"] == target:
                break
            if state["status"] == "paused" and state["error"] in {
                "transfer_limit",
                "proof_expired",
            }:
                state = await self.action("resume", stage_id=await self.stage())
                continue
            if (
                state["status"] == "paused"
                and state["error"] == "source_unavailable"
                and retries < 3
            ):
                # A busy local Docker host may time out. Resume only a confirmed paused job.
                await asyncio.sleep(2 ** (retries + 1))
                retries += 1
                self.metrics["network_retries"] = self.metrics.get("network_retries", 0) + 1
                state = await self.phase("resume")
                continue
            raise RuntimeError(
                f"{phase}: {state['status']} {state['error']} after {state['processed']}"
            )
        self.metrics[phase + "_seconds"] = round(time.monotonic() - start, 3)
        print(f"{phase}: {state['processed']} records, {state['counts']}", flush=True)
        return state

    async def inspect(self):
        # Cross-check every persisted draft, link and media reference against a separate oracle.
        from sqlalchemy import select

        from app.db.core_models import Content, Media
        from app.db.session import get_session_context

        total = self.metrics["posts"] + self.metrics["pages"]
        expected = {}
        for kind, count in (("post", self.metrics["posts"]), ("page", self.metrics["pages"])):
            for i in range(1, count + 1):
                slug = f"{kind}-{i:05}"
                other = "page" if kind == "post" else "post"
                target, n = (kind, i + 1) if i < count else (other, 1)
                expected[slug] = ("/blog/" if target == "post" else "/") + f"{target}-{n:05}"
        async with get_session_context() as db:
            rows = list(await db.scalars(select(Content)))
            uploads = list(await db.scalars(select(Media)))
        check(
            len(uploads) == 12 and all(Path(item.storage_path).is_file() for item in uploads),
            "Missing or duplicate imported PNG file",
        )
        check(len(rows) == total, "Missing or extra drafts")
        for row in rows:
            dest = expected.pop(row.slug)
            check(row.status == "draft", "Unexpected publication")
            check('href="' + dest + '"' in row.fields["body"], f"Unresolved link in {row.slug}")
            if int(row.slug.split("-")[1]) <= 12:
                check("/uploads/" in row.fields["body"], f"Missing local image in {row.slug}")
        check(not expected, "Missing slugs")
        self.metrics.update(drafts=len(rows), verified_links=total, uploaded_files=len(uploads))

    async def edit(self):
        path = "/api/content/post/post-00001"
        fields = (await self.request("GET", path)).json()["fields"]
        fields["title"] = "Editor correction"
        await self.request("PUT", path, json={"fields": fields})
        self.fixture.edit()

    async def report(self):
        path = "/api/content/post/post-00001"
        fields = (await self.request("GET", path)).json()["fields"]
        check(fields["title"] == "Editor correction", "A manual edit was overwritten")
        expected = {
            f"{SITE}/{kind}-{n:05}"
            for kind, size in (("post", self.metrics["posts"]), ("page", self.metrics["pages"]))
            for n in range(1, size + 1)
        }
        results = {}
        for name in ("report", "redirects"):
            response = await self.request("GET", self.prefix + "/" + name + ".csv")
            results[name] = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
        summary = (await self.request("GET", self.prefix + "/summary.json")).json()
        baseline = snapshot(summary)
        check(
            baseline["posts"] == self.metrics["posts"]
            and baseline["pages"] == self.metrics["pages"],
            "Baseline totals differ from the fixture",
        )
        rows = results["report"]
        kinds = Counter(row["kind"] for row in rows)
        pages = [row for row in rows if row["kind"] in ("post", "page")]
        check(len(pages) == len(expected), f"Wrong content totals: {kinds}")
        check(
            {row["source_url"].rstrip("/") for row in pages} == expected,
            "Not all source URLs accounted for",
        )
        check(
            all(
                row["state"] and (row["reason"] or row["state"] not in {"skipped", "conflict"})
                for row in rows
            ),
            "Unexplained outcome",
        )
        conflicts = [row for row in pages if row["state"] == "conflict"]
        check(
            len(conflicts) == 1
            and conflicts[0]["reason"] == "both_changed"
            and conflicts[0]["source_url"].rstrip("/") == SITE + "/post-00001",
            "Two-sided change was not reported",
        )
        check(
            kinds["link"] == len(expected)
            and summary["by_kind"]["link"] == {"linked": len(expected)},
            "Missing or unresolved links in the report",
        )
        check(
            summary["by_kind"]["image"] == {"imported": 24, "unavailable": 1},
            "Wrong media outcomes in summary",
        )
        check(
            any("absent.png" in row["source_url"] and row["reason"] for row in rows),
            "No reason for missing file",
        )
        check(
            summary["redirects"] == {"linked": len(expected) * 2},
            "Expected one alias and one permalink for each entry",
        )
        check(
            len({r["source_url"] for r in results["redirects"]}) == 2 * len(expected),
            "Duplicate redirect",
        )
        check(
            not summary["published_by_import"] and not summary["domain_switched"],
            "A migration must leave the domain and publication unchanged",
        )
        n = sum((self.metrics[kind] + 49) // 50 for kind in ("posts", "pages"))
        check(len(summary["batches"]) == 3 * n, "Duplicate or lost batch")
        self.metrics.update(
            urls_accounted=len(pages),
            conflicts=1,
            report=dict(kinds),
            redirects=len(results["redirects"]),
        )

    async def repeat_first(self):
        # The conflicting post is in the first batch. A second commit must also preserve it.
        state = await self.phase("apply")
        check(await self.batch(state), "Unable to replay the first batch")
        after = await self.status()
        check(
            after["processed"] == 50 and after["counts"].get("conflict") == 1,
            "Replay lost the conflict",
        )
        fields = (await self.request("GET", "/api/content/post/post-00001")).json()["fields"]
        check(fields["title"] == "Editor correction", "Replay overwrote the editor")
        self.metrics["replayed"] = after["processed"]

    async def finish(self):
        state = await self.recover()
        await self.advance(state, "ready")
        await self.advance(await self.phase("apply"), "completed")
        await self.inspect()
        await self.edit()
        await self.advance(await self.phase("recheck"), "ready")
        await self.report()
        await self.repeat_first()
        stopped = await self.action("cancel")
        check(
            stopped["status"] == "cancelled"
            and stopped["counts"] == {"edited": 1, "untouched": self.metrics["drafts"] - 1},
            "Cancelled job lost its draft classification",
        )
        await self.inspect()


async def worker(folder, fixture, restart, metrics):
    from sqlalchemy import select

    from app.api import wp_jobs
    from app.config import get_settings
    from app.core.redis import close_redis, init_redis
    from app.db.core_models import User
    from app.db.init_db import init_database
    from app.db.session import close_db, get_session_context
    from app.main import create_application
    from app.security.auth import create_token_pair

    settings = get_settings()
    if not restart:
        await init_database(settings.database_url, EMAIL, secrets.token_urlsafe(24))
    await init_redis(settings)
    try:
        async with get_session_context() as db:
            user_id = await db.scalar(select(User.id).where(User.email == EMAIL))

        async def authenticate(request):
            # This multi-pass drill may outlive a single short-lived editor token.
            token = create_token_pair(user_id, EMAIL, "super_admin", settings)
            request.headers["Authorization"] = "Bearer " + token.access_token

        transport = httpx.ASGITransport(app=create_application(), client=("127.0.0.1", 123))
        with fixture.transport(), patch.object(wp_jobs, "enqueue", lambda *args: None):
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://localhost",
                event_hooks={"request": [authenticate]},
            ) as client:
                job = Transfer(client, fixture, metrics)
                if restart:
                    await job.finish()
                else:
                    await job.start()
    finally:
        await close_redis()
        await close_db()
    metrics["requests"] += fixture.requests
    (folder / "run.json").write_text(json.dumps(metrics), encoding="utf8")


def child(folder, fixture, restart, metrics):
    # Set all storage and integration destinations before importing app modules.
    os.chdir(folder)
    os.environ.update(
        ENVIRONMENT="development",
        SECRET_KEY=secrets.token_hex(48),
        JWT_SECRET_KEY=secrets.token_hex(48),
        DATABASE_URL="sqlite+aiosqlite:///" + (folder / "lab.sqlite").as_posix(),
        REDIS_URL=f"redis://{fixture.auth}127.0.0.1:{fixture.redis}/0",
        UPLOADS_DIR=str(folder / "uploads"),
        BACKUPS_DIR=str(folder / "backups"),
        CONFIG_DIR=str(folder / "config"),
        PLUGIN_HOST_URL="",
        CLICKHOUSE_HOST="",
        OTEL_EXPORTER_OTLP_ENDPOINT="",
        MEILISEARCH_URL="",
        THEME_REVALIDATE_URL="",
        THEME_RUNTIME_URL="",
    )
    sys.path.insert(0, str(API))
    asyncio.run(worker(folder, fixture, restart, metrics))


def run(fixture, posts, pages):
    metrics = {"posts": posts, "pages": pages, "proofs": 0, "requests": 0}
    with tempfile.TemporaryDirectory(prefix="wp-migration-") as temporary:
        folder = Path(temporary)
        for restart in (False, True):
            ctx = multiprocessing.get_context("spawn")
            process = ctx.Process(target=child, args=(folder, fixture, restart, metrics))
            process.start()
            try:
                process.join(5400)
                check(process.exitcode == 0, f"WordPress drill failed in worker {process.exitcode}")
            finally:
                if process.is_alive():
                    process.terminate()
                    process.join()
            metrics = json.loads((folder / "run.json").read_text(encoding="utf8"))
    metrics.pop("job")
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="Use 60 posts and 12 pages")
    args = parser.parse_args()
    posts, pages = (60, 12) if args.smoke else (10_000, 500)
    with source(posts, pages) as fixture:
        print(json.dumps(run(fixture, posts, pages), indent=2))


if __name__ == "__main__":
    main()
