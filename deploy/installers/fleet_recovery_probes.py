"""API checks on a restored disposable copy. Never start workers or replay customer jobs."""

import hashlib
import json
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

import httpx
from fleet_recovery import require
from sqlalchemy import select, text, update

from app.api.admin import load_site_settings
from app.core.search import close_meilisearch, init_meilisearch
from app.db.core_models import Content, Media, Role, User
from app.db.models.media_library import MediaFingerprint
from app.db.models.plugin import Plugin
from app.db.models.sync_job import SyncJob
from app.db.models.webhook import Webhook
from app.db.session import close_db, get_session_context, init_db
from app.main import app
from app.security.auth import hash_password
from app.services.search_indexer import build_search_document, content_to_dict, reindex
from app.services.themes import load_theme_settings


def media_path(root, url, size):
    require(url.startswith("/uploads/") and "\\" not in url and ":" not in url)
    relative = url.removeprefix("/uploads/")
    require(not any(part in {"", ".", ".."} for part in relative.split("/")))
    path = (root / relative).resolve(strict=True)
    require(path.is_relative_to(root) and path.is_file() and path.stat().st_size == size)
    return path


async def verify_media(session, root):
    rows = await session.stream(
        select(Media, MediaFingerprint.digest)
        .outerjoin(MediaFingerprint, MediaFingerprint.media_id == Media.id)
        .execution_options(yield_per=200)
    )
    async for item, digest in rows:
        path = media_path(root, item.url, item.size)
        require(path == Path(item.storage_path))
        if digest:
            with path.open("rb") as photo:
                require(hashlib.file_digest(photo, "sha256").hexdigest() == digest)
        for variant in item.variants:
            media_path(root, variant["url"], variant["size"])


async def verify_imports(session):
    rows = await session.stream(
        text(
            "SELECT r.source_key,r.fingerprint,c.id FROM imported_sources r "
            "LEFT JOIN content c ON c.id=r.content_id"
        )
    )
    async for key, fingerprint, content in rows:
        require(
            content
            and re.fullmatch("[a-f0-9]{64}", key)
            and re.fullmatch("[a-f0-9]{64}", fingerprint)
        )
    # A WP record can outlive deleted content. Compare the durable identity, not the current slug.
    records = await session.stream(
        text(
            "SELECT r.content_id, r.baseline, j.id FROM wordpress_records r "
            "LEFT JOIN wordpress_jobs j ON j.id=r.job_id"
        )
    )
    async for content_id, baseline, job in records:
        if isinstance(baseline, str):
            baseline = json.loads(baseline)
        require(job and baseline.get("content_id", "") == content_id)


async def prepare(settings, password):
    async with get_session_context() as session:
        if settings.database_url.startswith("sqlite"):
            require((await session.execute(text("PRAGMA foreign_key_check"))).first() is None)
        await verify_media(session, settings.uploads_dir)
        await verify_imports(session)
        # No archived subscriber can receive the trial publication or submission.
        await session.execute(update(Webhook).values(is_active=False))
        await session.execute(update(Plugin).values(is_enabled=False))
        await session.execute(
            update(SyncJob)
            .where(SyncJob.channel == "search")
            .values(active_channel=None, lease_id=None)
        )
        # Exercise a restored account with a one-use password in this copy only.
        admin = await session.scalar(
            select(User).join(Role).where(Role.name == "super_admin", User.is_active.is_(True))
        )
        require(admin is not None)
        admin.password_hash = hash_password(password)
        await session.commit()
        return admin.email


async def search_documents(marker):
    """When public search is disabled, exercise the CMS document builder on a temporary index."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(slug, title, body)")
        async with get_session_context() as session:
            contents = await session.stream_scalars(
                select(Content)
                .where(Content.status == "published")
                .execution_options(yield_per=200)
            )
            async for content in contents:
                document = build_search_document(content_to_dict(content))
                db.execute(
                    "INSERT INTO docs VALUES(?,?,?)",
                    (document["slug"], document["title"], document["body"]),
                )
        require(
            db.execute("SELECT slug FROM docs WHERE docs MATCH ?", ("title:" + marker,)).fetchall()
            == [(marker,)]
        )


async def submit(client, headers, marker):
    fields = [{"key": "name", "label": {"en": "Name"}, "type": "text", "required": True}]
    form = (
        (
            await client.post(
                "/api/forms",
                headers=headers,
                json={
                    "slug": marker,
                    "title": {"en": "Trial"},
                    "submit_label": {"en": "Send"},
                    "fields": fields,
                    "published": True,
                    "channels": [],
                },
            )
        )
        .raise_for_status()
        .json()
    )
    url = "/api/public/forms/" + marker
    visitor = {"locale": "en", "version": 1}
    ticket = (await client.post(url + "/view", json=visitor)).raise_for_status().json()
    payload = {**visitor, **ticket, "consent": True, "website": "", "values": {"name": marker}}
    response = await client.post(url + "/submit", files={"payload": (None, json.dumps(payload))})
    require(response.raise_for_status().json() == {"ok": True})
    leads = (
        (
            await client.get(
                "/api/leads", headers=headers, params={"form_id": form["id"], "status": "new"}
            )
        )
        .raise_for_status()
        .json()
    )
    require(leads["total"] == 1 and leads["items"][0]["values"] == payload["values"])


async def publish(client, headers, marker):
    # A client's 'post' schema may require arbitrary fields. Use a private trial type instead.
    schema = {
        "name": marker,
        "label": "Trial",
        "fields": [{"name": "title", "label": "Title", "type": "text", "required": True}],
    }
    (await client.post("/api/content-types", headers=headers, json=schema)).raise_for_status()
    url = "/api/content/" + marker
    data = {"slug": marker, "fields": {"title": marker}, "status": "published"}
    (await client.post(url, headers=headers, json=data)).raise_for_status()
    post = (await client.get(url + "/" + marker)).raise_for_status().json()
    require(post["fields"]["title"] == marker and post["status"] == "published")


async def probe(settings):
    load_site_settings(settings)
    load_theme_settings(settings, writing=True)
    password = secrets.token_urlsafe(30)
    marker = "drill" + secrets.token_hex(7)
    await init_db(settings)
    try:
        email = await prepare(settings, password)
        if settings.search_enabled:
            await init_meilisearch(settings)
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 123))
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            health = (await client.get("/api/health")).raise_for_status().json()
            require(health["database"] == "healthy")
            payload = {"email": email, "password": password}
            auth = (await client.post("/api/auth/login", json=payload)).raise_for_status().json()
            headers = {"Authorization": "Bearer " + auth["access_token"]}
            await publish(client, headers, marker)
            if settings.search_enabled:
                await reindex()
                hits = (
                    (await client.get("/api/search", params={"q": marker}))
                    .raise_for_status()
                    .json()
                )
                require(any(hit["slug"] == marker for hit in hits["hits"]))
            else:
                await search_documents(marker)
            await submit(client, headers, marker)
    finally:
        await close_meilisearch()
        await close_db()
    return ["database", "media", "config", "imports", "search", "login", "publish", "submission"]
