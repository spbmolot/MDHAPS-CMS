"""Inspect existing translations. Only --apply writes corrected progress percentages."""

import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.api.content_types import overlay
from app.config import get_settings
from app.db.core_models import Content
from app.db.models.content_type import ContentType
from app.db.models.translation import ContentTranslation
from app.services.content_types import validate_content_fields
from app.services.plugins import active_plugins
from app.services.translation_state import translation_progress

BATCH_SIZE = 100


async def _replace_percentage(session: AsyncSession, row, percentage: int) -> bool:
    """Compare-and-set. Concurrent edits win. Never bump content timestamps or versions."""
    t = ContentTranslation.__table__
    result = await session.execute(
        update(t)
        .where(
            t.c.id == row.id,
            t.c.version == row.version,
            t.c.progress == row.progress,
            t.c.content_id == row.content_id,
            select(Content.id).where(
                Content.id == row.content_id, Content.version == row.original_version
            ).exists(),
        )
        .values(progress=percentage, updated_at=t.c.updated_at)
    )
    return result.rowcount == 1


async def inspect_translations(session: AsyncSession, *, apply: bool = False) -> dict:
    """Run in a dedicated session and return counts and opaque IDs only."""
    # The normal registry may seed new types. Never initialize anything during inspection.
    types = await session.execute(select(ContentType.name, ContentType.fields))
    stored = {k: {"fields": v} for k, v in types}
    schemas = overlay(stored, await active_plugins(session))
    summary = {
        "scanned": 0, "invalid": 0, "unknown_type": 0, "outdated": 0, "updated": 0, "conflicts": 0,
    }
    examples = []
    t = ContentTranslation
    query = (
        select(
            t.id, t.content_id, t.fields, t.version, t.progress, t.status, Content.content_type_id,
            Content.fields.label("original"), Content.version.label("original_version"),
        )
        .join(Content, Content.id == t.content_id)
        .order_by(t.id)
        .limit(BATCH_SIZE)
    )
    cursor = ""
    while rows := (await session.execute(query.where(t.id > cursor))).all():
        for row in rows:
            summary["scanned"] += 1
            schema = schemas.get(row.content_type_id)
            if (
                not schema
                or not isinstance(row.fields, dict)
                or validate_content_fields(schema, row.fields, translation=True)[1]
            ):
                reason = "invalid" if schema else "unknown_type"
                summary[reason] += 1
                if len(examples) < 20:
                    examples.append({"id": row.id, "reason": reason})
                continue
            percentage = translation_progress(
                schema, row.original, row.fields, published=row.status == "published"
            )
            if percentage != row.progress:
                summary["outdated"] += 1
                if apply:
                    changed = await _replace_percentage(session, row, percentage)
                    summary["updated" if changed else "conflicts"] += 1
        if apply:
            await session.commit()
        cursor = rows[-1].id
    return {**summary, "examples": examples}


async def main(apply: bool) -> None:
    url = make_url(get_settings().database_url)
    if url.get_backend_name() == "sqlite" and not Path(url.database or "").is_file():
        raise SystemExit("Select an existing SQLite database.")
    engine = create_async_engine(url, hide_parameters=True)
    try:
        async with AsyncSession(engine) as session:
            print(json.dumps(await inspect_translations(session, apply=apply)))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Update valid rows in batches of 100")
    asyncio.run(main(parser.parse_args().apply))
