"""Inspect legacy block links. Only --apply writes technical IDs, never editorial history."""

import argparse
import asyncio
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Literal, TypedDict, cast

from sqlalchemy import Row, Table, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.api.content_types import overlay
from app.config import get_settings
from app.db.core_models import Content
from app.db.models.content_type import ContentType
from app.db.models.translation import ContentTranslation, Locale
from app.services import sync_jobs
from app.services.block_identity import assign_block_ids, block_id_errors, has_blocks
from app.services.content_types import validate_content_fields
from app.services.plugins import active_plugins

BATCH_SIZE = 50


class Report(TypedDict):
    scanned: int
    translations: int
    planned: int
    updated: int
    unresolved: int
    invalid: int
    conflicts: int
    examples: list[dict[str, Any]]


def _check(definition: dict[str, Any], fields: Any, source: dict[str, Any] | None = None) -> bool:
    if not isinstance(fields, dict):
        return False
    _, errors = validate_content_fields(definition, fields, translation=source is not None)
    return not errors and not block_id_errors(definition, fields, source=source)


class ConcurrentEdit(Exception):
    pass


async def _save(
    session: AsyncSession, table: Table, row: Row[Any], values: dict[str, Any]
) -> None:
    # Technical metadata only. Versions and timestamps belong to editorial changes.
    columns = table.c
    changed = await session.execute(
        update(table)
        .where(columns.id == row.id, columns.version == row.version)
        .values(fields=values, updated_at=columns.updated_at)
    )
    if changed.rowcount != 1:
        raise ConcurrentEdit


async def inspect_blocks(session: AsyncSession, *, apply: bool = False) -> Report:
    """One short transaction per batch with atomic changes for each content tree."""
    # Unlike normal API initialization, inspection must not seed missing schemas.
    rows = await session.execute(select(ContentType.name, ContentType.fields))
    types = overlay({k: {"fields": v} for k, v in rows}, await active_plugins(session))
    kinds = [kind for kind, schema in types.items() if any(
        has_blocks(field) for field in schema.get("fields", [])
    )]
    summary: Report = {
        "scanned": 0, "translations": 0, "planned": 0, "updated": 0,
        "unresolved": 0, "invalid": 0, "conflicts": 0, "examples": [],
    }
    t = ContentTranslation
    cursor = ""

    def issue(
        row: Row[Any], reason: Literal["unresolved", "invalid", "conflicts"], paths: list[str] | None = None
    ) -> None:
        summary[reason] += len(paths) if paths else 1
        if len(summary["examples"]) < 50:
            detail = {"id": row.id, "reason": reason}
            if paths:
                detail.update(content_id=row.content_id, locale=row.code, paths=paths)
            summary["examples"].append(detail)

    while kinds:
        query = (
            select(Content.id, Content.content_type_id, Content.slug, Content.version, Content.fields)
            .where(Content.content_type_id.in_(kinds), Content.id > cursor)
            .order_by(Content.id).limit(BATCH_SIZE)
        )
        if apply:
            # SQLite does not implement FOR UPDATE. Acquire its writer lock before
            # reading so another maintenance run cannot assign a second set of IDs.
            if session.get_bind().dialect.name == "sqlite":
                await session.execute(text("BEGIN IMMEDIATE"))
            else:
                query = query.with_for_update()
        pages = (await session.execute(query)).all()
        if not pages:
            if apply:
                await session.commit()
            break
        translated = defaultdict(list)
        variants = (
            select(t.content_id, t.id, t.version, t.fields, Locale.code)
            .join(Locale, Locale.id == t.locale_id)
            .where(t.content_id.in_([p.id for p in pages]))
            .order_by(t.id)
        )
        if apply:
            variants = variants.with_for_update(of=t)
        for row in (await session.execute(variants)).all():
            translated[row.content_id].append(row)
        for page in pages:
            definition = types[page.content_type_id]
            summary["scanned"] += 1
            if not _check(definition, page.fields):
                issue(page, "invalid")
                continue
            original, _ = assign_block_ids(definition, page.fields)
            changes = []
            if original != page.fields:
                changes.append((Content.__table__, page, original))
            for variant in translated[page.id]:
                summary["translations"] += 1
                if not _check(definition, variant.fields, original):
                    issue(variant, "invalid")
                    continue
                linked, pending = assign_block_ids(definition, variant.fields, source=original)
                if pending:
                    issue(variant, "unresolved", pending)
                if linked != variant.fields:
                    changes.append((t.__table__, variant, linked))
            summary["planned"] += len(changes)
            if not apply or not changes:
                continue
            try:
                async with session.begin_nested():
                    for table, row, fields in changes:
                        await _save(session, cast(Table, table), row, fields)
                    sync_jobs.enqueue_content(session, {
                        "id": page.id, "slug": page.slug, "content_type_id": page.content_type_id
                    })
                summary["updated"] += len(changes)
            except ConcurrentEdit:
                issue(page, "conflicts")
        if apply:
            await session.commit()
        cursor = pages[-1].id
    return summary


async def main(apply: bool) -> None:
    url = make_url(get_settings().database_url)
    if url.get_backend_name() == "sqlite" and not Path(url.database or "").is_file():
        raise SystemExit("Select an existing SQLite database.")
    engine = create_async_engine(url, hide_parameters=True)
    try:
        async with AsyncSession(engine) as session:
            report = await inspect_blocks(session, apply=apply)
            print(json.dumps(report, ensure_ascii=False))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Assign IDs in short transactions")
    asyncio.run(main(parser.parse_args().apply))
