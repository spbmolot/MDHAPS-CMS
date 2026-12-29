"""Read local exports from the disposable WordPress fixture, without a network target."""
import base64
import hashlib
import json
import secrets
from pathlib import Path
from unittest.mock import patch

from wordpress_lab import SITE


def capture(fixture, path):
    export = fixture.php(Path(__file__).with_suffix(".php").read_text("utf8"))
    with path.open("xb") as output:
        output.write(export.encode() + b"\n")


class LocalFixture:
    # Only the disposable test environment, never a remote site or a production database.
    auth = ""
    redis = 9
    requests = 0

    def transport(self):
        import fakeredis.aioredis

        return patch(
            "app.security.auth._redis_client", fakeredis.aioredis.FakeRedis(decode_responses=True)
        )


class Snapshot:
    def __init__(self, metrics):
        self.metrics = metrics
        self.path = Path("fixture.ndjson")
        self.current_pass = ""
        self.offsets = []
        self.pictures = {}

    async def create(self, owner):
        from app.config import get_settings
        from app.db.models.wp_jobs import WordPressJob
        from app.db.session import get_session_context
        from app.services.content_types import ensure_content_types_initialized

        self.metrics["export_sha256"] = hashlib.sha256(self.path.read_bytes()).hexdigest()
        async with get_session_context() as db:
            await ensure_content_types_initialized(db, get_settings())
            job = WordPressJob(
                id=secrets.token_hex(16),
                owner=owner,
                active_owner=owner,
                site=SITE,
                stage_id=secrets.token_hex(16),
                media=True,
                batch_size=50,
                wp_type="both",
            )
            db.add(job)
            await db.commit()
            return {"id": job.id, "generation": job.generation}

    async def phase(self, identifier, name):
        # Local exports have no remote authorization stage. Advance only a local test job.
        from app.db.models.wp_jobs import WordPressJob
        from app.db.session import get_session_context

        async with get_session_context() as db:
            job = await db.get(WordPressJob, identifier)
            required = {"resume": "paused", "apply": "ready", "recheck": "completed"}[name]
            if job.status != required or job.site != SITE:
                raise RuntimeError("Unexpected snapshot phase")
            if name != "resume":
                job.phase = name
                job.processed = 0
                job.cursor = {"totals": job.cursor["totals"]} if name == "apply" else {}
                if name == "recheck":
                    job.scan += 1
                    job.total = 0
            job.generation += 1
            job.status = "running"
            job.active_owner = job.owner
            await db.commit()
            return {"id": job.id, "generation": job.generation, "phase": job.phase}

    def open(self, phase):
        from app.services import transfer_images

        self.current_pass = phase
        self.offsets = []
        with self.path.open("rb") as source:
            header = json.loads(source.readline())
            self.metrics["wordpress"] = header["wordpress"]
            self.pictures = {
                url: transfer_images.clean(base64.b64decode(data, validate=True), "image/png")
                for url, data in header["files"].items()
            }
            for _ in range(self.metrics["posts"] + self.metrics["pages"]):
                self.offsets.append(source.tell())
                if not source.readline():
                    raise RuntimeError("Short WordPress export")
            if source.read(1):
                raise RuntimeError("Unexpected extra records in the export")

    def page(self, job, cache):
        from app.services import wp_apply, wp_source

        if job.phase != self.current_pass:
            self.open(job.phase)
        collection = wp_source.collections(job)[job.cursor.get("index", 0)]
        total = self.metrics[collection]
        number = job.cursor.get("pages", 0) + 1
        count = min(job.batch_size, total - (number - 1) * job.batch_size)
        with self.path.open("rb") as source:
            source.seek(self.offsets[job.processed])
            rows = [json.loads(source.readline()) for _ in range(count)]
        if self.metrics.get("edited_source") and not job.processed:
            rows[0]["title"]["rendered"] = "Changed in local WordPress export"
        items = wp_apply.inspect_batch(SITE, rows)
        if not items or any(i.kind != collection[:-1] for i in items):
            raise RuntimeError("Wrong source collection")
        page = wp_source.Page(collection, number, total, items)
        if job.phase == "apply":
            for item in items:
                for src in item.images:
                    if src not in self.pictures:
                        page.errors[src] = "unavailable"
                    elif src not in cache.images:
                        page.pictures[src] = self.pictures[src]
        return page

    async def batch(self, state, cache):
        # Only local bytes from the fixture are used. The separate REST drill covers HTTP.
        from fastapi import BackgroundTasks

        from app.db.session import get_session_context
        from app.services import wp_jobs

        background = BackgroundTasks()
        async with get_session_context() as session:
            job = await wp_jobs._current(session, state["id"], state["generation"], lock=True)
            user = await wp_jobs.actor(session, job)
            if job.phase == "apply" and cache.targets is None:
                cache.targets = await wp_jobs.targets_for(session, job)
            page = self.page(job, cache)
            await wp_jobs._persist(session, job, user, page, cache, 0, background)
        await background()
        return job.status == "running"
