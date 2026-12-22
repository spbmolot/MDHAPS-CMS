"""Create only throwaway services. Never accept an external index or writable site database."""
import asyncio
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

import httpx

IMAGE = "getmeili/meilisearch:v1.13.3"


def profile(path: Path):
    """Read counts and average sizes only, without making a copy of any content."""
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        groups = con.execute(
            """SELECT content_type_id, status, count(*),
            round(avg(length(cast(fields as blob)))) FROM content
            GROUP BY content_type_id, status ORDER BY content_type_id, status"""
        ).fetchall()
        translated = con.execute(
            """SELECT count(*) FROM content_translations t JOIN content c
            ON c.id=t.content_id WHERE c.status='published' AND t.status='published'"""
        ).fetchone()[0]
    finally:
        con.close()
    if not any(kind == "post" and state == "published" for kind, state, *_ in groups):
        raise ValueError("Expected at least one published post")
    return {
        "groups": [dict(kind=k, status=s, count=n, bytes=int(size)) for k, s, n, size in groups],
        "translations": translated,
    }


@contextmanager
def meili():
    key = secrets.token_hex(24)
    container = subprocess.check_output(
        [
            "docker",
            "run",
            "--rm",
            "-d",
            *(
                ["--add-host", "host.docker.internal:host-gateway"]
                if sys.platform == "linux"
                else []
            ),
            "-p",
            "127.0.0.1::7700",
            "-e",
            f"MEILI_MASTER_KEY={key}",
            "-e",
            "MEILI_NO_ANALYTICS=true",
            IMAGE,
        ],
        text=True,
    ).strip()
    try:
        host = subprocess.check_output(["docker", "port", container, "7700"], text=True).strip()
        if not host.startswith("127.0.0.1:"):
            raise RuntimeError("Expected a private Docker port")
        url = "http://" + host
        with httpx.Client(timeout=1, trust_env=False) as client:
            for _ in range(100):
                try:
                    if client.get(url + "/health").is_success:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.2)
            else:
                raise RuntimeError("Temporary Meilisearch is unavailable")
        yield url, key
    finally:
        subprocess.run(["docker", "stop", "-t", "3", container], check=True)


def configure(root, search, tick, embed=None):
    # Called in the dedicated CLI process before importing any application modules.
    from app.config import Settings, get_settings

    get_settings.cache_clear()
    if "app.main" in sys.modules or "app.db.session" in sys.modules:
        raise RuntimeError("Run the pilot in a fresh Python process")
    Settings.model_config["env_file"] = None
    for key in tuple(os.environ):
        if key.lower() in Settings.model_fields:
            del os.environ[key]
    os.environ.update(
        SECRET_KEY=secrets.token_hex(32),
        JWT_SECRET_KEY=secrets.token_hex(32),
        DATABASE_URL=f"sqlite+aiosqlite:///{root.as_posix()}/site.db",
        CONFIG_DIR=str(root / "config"),
        UPLOADS_DIR=str(root / "uploads"),
        BACKUPS_DIR=str(root / "backups"),
        SCHEDULER_INTERVAL_SECONDS=str(tick),
        REDIS_URL="redis://127.0.0.1:9/0?socket_connect_timeout=0.05",
        SEARCH_ENABLED="true",
        MEILISEARCH_URL=search[0],
        MEILISEARCH_MASTER_KEY=search[1],
        NO_PROXY="localhost,127.0.0.1",
        DEBUG="false",
        ENVIRONMENT="development",
    )
    if embed:
        os.environ.update(
            SEARCH_SEMANTIC_ENABLED="true",
            SEARCH_SEMANTIC_PROVIDER="openai",
            SEARCH_SEMANTIC_OPENAI_BASE_URL=embed[0],
            SEARCH_SEMANTIC_OPENAI_API_KEY=embed[1],
            SEARCH_SEMANTIC_MODEL="multilingual-e5-small",
            SEARCH_SEMANTIC_DIMENSIONS="384",
        )


def synthetic(shape, scale):
    """Preserve the status/type mix and approximate the serialized field size."""
    remaining = shape["translations"] * scale
    for group in shape["groups"]:
        for _ in range(group["count"] * scale):
            fields = {
                "title": "CMS content",
                "body": "content " * max(1, (group["bytes"] - 36) // 8),
            }
            translated = group["status"] == "published" and remaining > 0
            if translated:
                remaining -= 1
            yield (
                group["kind"],
                group["status"],
                fields,
                ({"title": "Материал"} if translated else None),
            )


async def populate(records):
    from sqlalchemy import select

    from app.config import get_settings
    from app.core.datetimes import utc_now
    from app.db.core_models import Content, User
    from app.db.init_db import init_database
    from app.db.models.translation import ContentTranslation, Locale
    from app.db.session import get_session_context
    from app.services.content_types import ensure_content_types_initialized

    settings = get_settings()
    if (
        settings.database_url != os.environ["DATABASE_URL"]
        or settings.meilisearch_url != os.environ["MEILISEARCH_URL"]
    ):
        raise RuntimeError("Not using the isolated configuration")
    await init_database(settings.database_url, "pilot@example.com", secrets.token_hex(24))
    async with get_session_context() as db:
        user = await db.scalar(select(User.id))
        await ensure_content_types_initialized(db, settings)
        ru = Locale(code="ru", name="Russian", native_name="Русский")
        db.add(ru)  # Revision 011 seeds the default English locale.
        for slug, kind, state, fields, translation in records:
            item = Content(
                slug=slug,
                content_type_id=kind,
                status=state,
                fields=fields,
                created_by=user,
                updated_by=user,
                published_at=utc_now() if state == "published" else None,
            )
            db.add(item)
            if translation:
                db.add(
                    ContentTranslation(
                        content=item, locale=ru, status="published", fields=translation
                    )
                )
        await db.commit()


@asynccontextmanager
async def api():
    import uvicorn

    from app.main import app

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError("Server did not start")
                await asyncio.sleep(0.02)
            async with httpx.AsyncClient(
                base_url=f"http://127.0.0.1:{port}/api/", timeout=60, trust_env=False
            ) as client:
                yield client
        finally:
            server.should_exit = True
            await task
