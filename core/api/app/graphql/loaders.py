"""Per-request batch loaders for the GraphQL resolvers (N+1 protection).

Both loaders batch by identity only; every visibility decision (drafts,
translation status, active locales) is taken by the resolvers after loading,
so cached loader results never leak across principals — a loader instance
lives exactly one request inside its context dict.

Key shapes:
- content:      (content_type_id, slug)            -> Content | None
- translations: (content_id, locale_code)          -> _TranslationRow | None

The OR-of-ANDs shape is deliberate: it compiles identically on SQLite and
PostgreSQL without relying on row-value IN support. Batch sizes are bounded
by the GraphQL pagination limit (<= 1000) times the requested relation fields.
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import selectinload
from strawberry.dataloader import DataLoader

from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale


@dataclass(frozen=True)
class TranslationRow:
    """One translation plus the active flag of its locale."""

    fields: dict[str, Any]
    meta: dict[str, Any] | None
    status: str
    locale_active: bool


async def _batch_content(session, keys: list[tuple[str, str]]) -> list[Content | None]:
    unique = list(dict.fromkeys(keys))
    clauses = [
        and_(Content.content_type_id == content_type, Content.slug == slug)
        for content_type, slug in unique
    ]
    result = await session.execute(
        select(Content)
        .options(selectinload(Content.creator), selectinload(Content.updater))
        .where(or_(*clauses))
    )
    by_key = {(row.content_type_id, row.slug): row for row in result.scalars().all()}
    return [by_key.get(key) for key in keys]


async def _batch_translations(session, keys: list[tuple[str, str]]) -> list[TranslationRow | None]:
    unique = list(dict.fromkeys(keys))
    clauses = [
        and_(ContentTranslation.content_id == content_id, Locale.code == locale_code)
        for content_id, locale_code in unique
    ]
    result = await session.execute(
        select(ContentTranslation, Locale)
        .join(Locale, ContentTranslation.locale_id == Locale.id)
        .where(or_(*clauses))
    )
    by_key = {}
    for translation, locale in result.all():
        by_key[(translation.content_id, locale.code)] = TranslationRow(
            fields=translation.fields or {},
            meta=translation.meta,
            status=translation.status,
            locale_active=locale.is_active,
        )
    return [by_key.get(key) for key in keys]


@dataclass
class Loaders:
    content: DataLoader
    translations: DataLoader


def get_loaders(context: dict) -> Loaders:
    """Request-scoped loaders, created lazily inside the shared context dict."""
    loaders = context.get("loaders")
    if loaders is None:
        session = context["session"]
        loaders = Loaders(
            content=DataLoader(load_fn=lambda keys: _batch_content(session, keys)),
            translations=DataLoader(load_fn=lambda keys: _batch_translations(session, keys)),
        )
        context["loaders"] = loaders
    return loaders
