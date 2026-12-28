"""Read-only overview of translations of the current saved originals."""

from collections.abc import Iterator
from datetime import datetime
from itertools import islice
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.i18n import LocaleResponse
from app.db.core_models import Content
from app.db.models.content_version import ContentVersion
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session
from app.security.auth import require_permission
from app.services.translation_matrix import State, lookup
from app.services.translation_state import (
    repeated_weeks,
    shared_schema,
    translation_cells,
    translation_fields,
    version_differences,
    with_translations,
)

router = APIRouter(
    dependencies=[
        Depends(require_permission("content:read")),
        Depends(require_permission("translations:read")),
        Depends(require_permission("versions:read")),
    ]
)
MAX_CHANGES = 100


class Cell(BaseModel):
    state: State
    status: str | None
    source_version: int | None
    version: int | None


class Source(BaseModel):
    id: str
    content_type: str
    slug: str
    title: str
    version: int
    status: str
    updated_at: datetime
    translations: dict[str, Cell]


class Matrix(BaseModel):
    page: int
    page_size: int
    total: int
    locales: list[LocaleResponse]
    default_locale: LocaleResponse | None
    content_types: list[str]
    counts: dict[State, int]
    items: list[Source]


class Change(BaseModel):
    path: str
    kind: Literal["added", "removed", "changed"]
    before: Any
    after: Any
    translated: Any


class Comparison(BaseModel):
    version: int
    source_version: int | None
    history_available: bool
    changes: list[Change]
    truncated: bool


def _translated_value(value: Any, path: list[str | int]) -> Any:
    for part in path:
        if isinstance(value, dict) and isinstance(part, str):
            value = value.get(part)
        elif isinstance(value, list) and isinstance(part, int) and part < len(value):
            value = value[part]
        else:
            return None
    return value


def _changes(
    before: dict, after: dict, translated: dict, shared: tuple[str, ...]
) -> Iterator[Change]:
    """Use version history's positional list comparison and the form's dot paths."""
    kinds = {"add": "added", "remove": "removed", "replace": "changed"}
    affected = set()
    for path, text in repeated_weeks(before, after, translated, shared):
        affected.add(path)
        yield Change(
            path=path,
            kind="changed",
            before=before["minimum_weeks"],
            after=after.get("minimum_weeks"),
            translated=text,
        )
    for diff in version_differences(
        translation_fields(before, shared), translation_fields(after, shared), []
    ):
        path = ".".join(map(str, diff["path"]))
        if path in affected:
            continue
        yield Change(
            path=path,
            kind=kinds[diff["kind"]],
            before=diff.get("old"),
            after=diff.get("new"),
            translated=_translated_value(translated, diff["path"]),
        )


@router.get("")
async def translations(
    session: AsyncSession = Depends(get_session),
    q: str = Query("", max_length=200),
    content_type: str | None = Query(None, max_length=100),
    content_id: str | None = Query(None, max_length=100),
    locale: str | None = Query(None, max_length=10),
    state: State | None = None,
    page: int = Query(1, ge=1, le=2_000_000_000),
    page_size: int = Query(25, ge=1, le=100),
) -> Matrix:
    """Count language cells before applying state, then page by distinct originals."""
    if "\0" in q:
        raise HTTPException(422, "Invalid search")
    targets, default, kinds, total, counts, ids = await lookup(
        session, q, content_type, content_id, locale, state, page, page_size
    )

    # Even when filtering on one locale, return every active cell of the
    # selected originals. Only load their public matrix fields on this page.
    items: dict[str, Source] = {}
    if ids:
        cells = await translation_cells(session)
        rows = await session.execute(
            cells.add_columns(
                Content.id,
                Content.content_type_id,
                Content.slug,
                Content.fields["title"].as_string().label("title"),
                Content.status,
                Content.version,
                Content.updated_at,
            ).where(Content.id.in_(ids))
        )
        for row in rows:
            if row.id not in items:
                items[row.id] = Source(
                    id=row.id,
                    content_type=row.content_type_id,
                    slug=row.slug,
                    title=str(row.title or row.slug),
                    status=row.status,
                    version=row.version,
                    updated_at=row.updated_at,
                    translations={},
                )
            items[row.id].translations[row.code] = Cell(
                state=row.state,
                status=row.translation_status,
                source_version=row.source_version,
                version=row.translation_version,
            )
    return Matrix(
        page=page,
        page_size=page_size,
        total=total,
        locales=[LocaleResponse.model_validate(x, from_attributes=True) for x in targets],
        default_locale=(
            LocaleResponse.model_validate(default, from_attributes=True) if default else None
        ),
        content_types=kinds,
        counts=counts,
        items=[items[uid] for uid in ids],
    )


@router.get("/{content_type}/{slug}/{locale}")
async def compare(
    content_type: str,
    slug: str,
    locale: str,
    session: AsyncSession = Depends(get_session),
) -> Comparison:
    """Diff the source saved for this translation against the current source."""
    t = ContentTranslation
    row = (
        await session.execute(
            with_translations(
                select(
                    Content.version,
                    Content.fields,
                    t.source_version,
                    t.fields.label("translated"),
                    ContentVersion.fields.label("baseline"),
                )
            ).where(
                Content.content_type_id == content_type,
                Content.slug == slug,
                Locale.code == locale,
            )
        )
    ).one_or_none()
    if not row:
        raise HTTPException(404, "Original or active locale not found")
    baseline = row.fields if row.source_version == row.version else row.baseline
    shared = (await shared_schema(session)).get(content_type, ())
    changes = (
        list(islice(_changes(baseline, row.fields, row.translated, shared), MAX_CHANGES + 1))
        if baseline is not None
        else []
    )
    return Comparison(
        version=row.version,
        source_version=row.source_version,
        history_available=baseline is not None,
        changes=changes[:MAX_CHANGES],
        truncated=len(changes) > MAX_CHANGES,
    )
