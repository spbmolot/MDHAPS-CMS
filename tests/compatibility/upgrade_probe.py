"""Run inside the selected release. Only the upgrade harness supplies a database."""

import asyncio
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

EMAIL = "editor@example.org"
PUBLIC = "/api/public/forms/request"
PAGE = "/api/content/page/printer"
POST = "/api/content/post/workshop"
RU = "/api/i18n/content/post/workshop/translations"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def seed(client, headers):
    client.post(
        "/api/i18n/locales",
        headers=headers,
        json={
            "code": "ru",
            "name": "Russian",
            "native_name": "Русский",
        },
    ).raise_for_status()
    client.post(
        "/api/content/post",
        headers=headers,
        json={
            "slug": "workshop",
            "status": "published",
            "fields": {"title": "Print workshop", "body": "Saturday, 10am"},
        },
    ).raise_for_status()
    client.post(
        RU,
        headers=headers,
        json={
            "locale_code": "ru",
            "status": "published",
            "fields": {"title": "Мастерская", "body": "В субботу в 10:00"},
        },
    ).raise_for_status()
    example = Path("../../examples/page-builder")
    fields = json.loads((example / "content-types.json").read_text(encoding="utf8"))["page"]["fields"]
    client.put("/api/content-types/page", headers=headers, json={"fields": fields}).raise_for_status()
    page = json.loads((example / "page.json").read_text(encoding="utf8"))
    require(page["fields"]["blocks"], "Missing example blocks")
    client.post(
        "/api/content/page",
        headers=headers,
        json={
            **page,
            "slug": "printer",
            "status": "published",
        },
    ).raise_for_status()
    photo = io.BytesIO()
    Image.new("RGB", (380, 240), "blue").save(photo, "PNG")
    media = (
        client.post(
            "/api/media/upload",
            headers=headers,
            files={"file": ("example.png", photo.getvalue(), "image/png")},
        )
        .raise_for_status()
        .json()
    )
    client.post(
        "/api/forms",
        headers=headers,
        json={
            "slug": "request",
            "title": {"en": "Visit", "ru": "Записаться"},
            "submit_label": {"en": "Send"},
            "published": True,
            "fields": [
                {
                    "type": "email",
                    "key": "email",
                    "label": {"en": "Email"},
                    "required": True,
                }
            ],
        },
    ).raise_for_status()
    submit(client, 0)
    return media["url"]


def submit(client, number):
    contact = {"version": 1, "locale": "ru"}
    challenge = client.post(PUBLIC + "/view", json=contact).raise_for_status().json()
    body = dict(
        **contact,
        **challenge,
        values={"email": f"visitor{number}@example.org"},
        consent=True,
        website="",
    )
    response = client.post(PUBLIC + "/submit", files={"payload": (None, json.dumps(body))})
    require(response.raise_for_status().json().get("ok"), "Inquiry not accepted")


async def schema(url, media):
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            revision = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
            path = (
                await conn.execute(
                    text("SELECT storage_path FROM media WHERE url=:url"),
                    {"url": media},
                )
            ).scalar_one()
            require(
                Path(path).is_relative_to(os.environ["UPLOADS_DIR"]) and Path(path).is_file(),
                "Media storage not rebased",
            )
            if engine.dialect.name == "sqlite":
                require(
                    (await conn.execute(text("PRAGMA integrity_check"))).scalar_one() == "ok",
                    "SQLite integrity check failed",
                )
                require(
                    not (await conn.execute(text("PRAGMA foreign_key_check"))).first(),
                    "SQLite foreign key check failed",
                )
            return revision
    finally:
        await engine.dispose()


def snapshot(client, headers, media, count):
    data = {}
    for path in (
        POST,
        PAGE,
        RU + "/ru",
        *("/api/content/post/upgrade-" + str(i) for i in range(1, count + 1)),
    ):
        record = client.get(path).raise_for_status().json()
        data[path] = {key: record[key] for key in ("id", "fields", "status", "version")}
    data["form"] = client.get(PUBLIC).raise_for_status().json()
    desk = client.get("/api/leads", headers=headers).raise_for_status().json()
    require(desk["total"] == len(desk["items"]) == count + 1, "Unexpected inquiry count")
    data["leads"] = {
        row["id"]: {
            k: row[k]
            for k in (
                "form_id",
                "version",
                "form_version",
                "locale",
                "status",
                "values",
                "consent_at",
            )
        }
        for row in desk["items"]
    }
    require(
        {row["values"]["email"] for row in desk["items"]}
        == {f"visitor{number}@example.org" for number in range(count + 1)},
        "Missing inquiry",
    )
    data["media"] = hashlib.sha256(client.get(media).raise_for_status().content).hexdigest()
    return data


def require_lab_database(url):
    # A second boundary at the point where the probe can seed or migrate data.
    # A directly invoked probe must not accept an installation's DATABASE_URL.
    root = Path(os.environ["CONFIG_DIR"]).parent.resolve(strict=True)
    require(
        root.name in ("source", "restored") and root.parent.parent.name.startswith("mdhaps-upgrade-"),
        "Expected a disposable upgrade site",
    )
    if url == "sqlite+aiosqlite:///" + (root / "site.db").as_posix():
        return
    require(
        re.fullmatch(
            r"postgresql\+asyncpg://postgres:[0-9a-f]{48}@127\.0\.0\.1:[0-9]+/upgrade_[0-9a-f]{20}", url
        )
        and url.endswith("/" + os.environ.get("PGDATABASE", "")),
        "Unexpected upgrade database",
    )


def main():
    from app import __version__
    from app.db.init_db import init_database

    request = json.load(sys.stdin)
    action = request["action"]
    url = os.environ["DATABASE_URL"]
    require_lab_database(url)
    password = os.environ["MDHAPS_DRILL_PASSWORD"]
    require(action in ("seed", "upgrade", "rollback"), "Unexpected action")
    if action != "rollback":
        credentials = (EMAIL, password) if action == "seed" else ()
        asyncio.run(init_database(url, *credentials))
    from app.main import app

    with TestClient(app) as client:
        health = client.get("/api/health").raise_for_status().json()
        require(health["database"] == "healthy", "Database is unavailable")
        auth = client.post("/api/auth/login", json={"email": EMAIL, "password": password})
        headers = {"Authorization": "Bearer " + auth.raise_for_status().json()["access_token"]}
        media = seed(client, headers) if action == "seed" else request["media"]
        count = request["count"]
        before = snapshot(client, headers, media, count)
        if action == "upgrade":
            count += 1
            client.post(
                "/api/content/post",
                headers=headers,
                json={
                    "slug": "upgrade-" + str(count),
                    "status": "published",
                    "fields": {
                        "title": "New publication " + str(count),
                        "body": __version__,
                    },
                },
            ).raise_for_status()
            submit(client, count)
        if action == "rollback":
            require(request["excluded"] > 0, "Missing rollback scope")
            for i in range(1, request["excluded"] + 1):
                require(
                    client.get(f"/api/content/post/upgrade-{i}").status_code == 404,
                    "Post-backup write leaked into rollback",
                )
        after = snapshot(client, headers, media, count) if action == "upgrade" else before
    result = {
        "version": __version__,
        "revision": asyncio.run(schema(url, media)),
        "before": before,
        "after": after,
        "media": media,
    }
    print("UPGRADE_PROBE=" + json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
