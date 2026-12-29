"""Check 100,000 published articles without touching any site database.

Run from the repository root with the API's virtual environment:
    python tests/load/tag_catalog.py
Outputs JSON. Times cover the navigation handler, not HTTP or rendering.
"""

import asyncio
import json
import os
import secrets
import sys
from pathlib import Path
from time import perf_counter
from unittest.mock import patch


async def check():
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from app.api import catalog_views
    from app.db.base import Base
    from app.db.repositories.content import ContentRepository

    db = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with db.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.execute(
                text(
                    """
                    WITH RECURSIVE n(i) AS (
                        SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<100000
                    )
                    INSERT INTO content (
                        id, slug, content_type_id, status, created_by, updated_by,
                        created_at, published_at, fields
                    )
                    SELECT printf('%07d',i),'slug-'||i,'post','published','test','test',
                        datetime('2025-01-01','+'||i||' seconds'),
                        datetime('2025-01-01','+'||i||' seconds'),
                        json_object('title','post-'||i,'tags','garden, zone-'||(i%25))
                    FROM n"""
                )
            )
            await conn.execute(
                text(
                    """INSERT INTO locales (id,code,name,native_name,is_default,is_active,direction)
                    VALUES ('ru','ru','Russian','Русский',0,1,'ltr')"""
                )
            )
            await conn.execute(
                text(
                    """INSERT INTO content_translations (
                        id,content_id,locale_id,status,progress,fields
                    )
                    SELECT id,id,'ru','published',100,
                        json_object('title','ru-'||slug,'tags',json_array('сад', 'редкое'))
                    FROM content WHERE slug IN ('slug-2','slug-50000')"""
                )
            )
        samples = []
        async with AsyncSession(db) as session:
            repo = ContentRepository(session)
            for _ in range(4):
                for case, value, locale, expected in (
                    ("common", "garden, zone-0", "en", [100000, 99975, 99950]),
                    ("rare", "garden, unique", "en", [100000, 99999, 99998]),
                    ("translated", "garden, unique", "ru", [2]),
                ):
                    await session.execute(
                        text(
                            "UPDATE content SET fields=json_set(fields,'$.tags',:tag) "
                            "WHERE slug='slug-50000'"
                        ),
                        {"tag": value},
                    )
                    with patch.object(
                        catalog_views,
                        "_localized_tags",
                        wraps=catalog_views._localized_tags,
                    ) as extract:
                        start = perf_counter()
                        data = await catalog_views.navigation("slug-50000", session, locale)
                        duration = perf_counter() - start
                    related = [item["slug"] for item in data["related"]]
                    if related != [f"slug-{i}" for i in expected]:
                        raise RuntimeError(f"{case} returned {related}")
                    if extract.call_count > catalog_views._TAG_BATCH + 2:
                        raise RuntimeError("Navigation scanned the archive in Python")
                    samples.append(
                        {
                            "case": case,
                            "ms": round(duration * 1000, 3),
                            "tag_reads": extract.call_count,
                            "related": related,
                        }
                    )
            for locale, tag, expected in (
                ("en", "unique", 1),
                ("ru", "unique", 0),
                ("ru", "редкое", 2),
            ):
                _, total = await repo.tagged_page("post", "published", tag, locale, 0, 10)
                if total != expected:
                    raise RuntimeError(f"Unexpected {locale} count for {tag!r}: {total}")
        return {"engine": "sqlite-memory", "articles": 100000, "translations": 2, "samples": samples}
    finally:
        await db.dispose()


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core/api"))
    os.environ.update(
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        SECRET_KEY=secrets.token_hex(32),
        JWT_SECRET_KEY=secrets.token_hex(32),
    )
    print(json.dumps(asyncio.run(check()), indent=2))
