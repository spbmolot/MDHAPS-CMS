"""Live effects that cannot be inferred from page references in a cached audit."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.core_models import Content
from app.db.form_models import Form
from app.db.models.translation import ContentTranslation, Locale
from app.services.form_catalog import TYPES

FORM_PAGE_SIZE = 20


async def deletion_impact(
    session: AsyncSession, content_id: str, kind: str, *, forms_page: int
) -> dict[str, Any]:
    # Include inactive languages and unpublished translations. They are still
    # removed by the content foreign key even when absent from the public site.
    languages = await session.execute(
        select(Locale.code, ContentTranslation.status)
        .select_from(ContentTranslation)
        .join(Locale, Locale.id == ContentTranslation.locale_id)
        .where(ContentTranslation.content_id == content_id)
        .order_by(Locale.code)
    )
    result: dict[str, Any] = {
        "translations": [{"locale": code, "status": status} for code, status in languages],
        "forms": [],
        "forms_total": 0,
        "blocked_total": 0,
    }
    if kind not in TYPES:
        return result

    live = select(Content.id).where(Content.status == "published", Content.content_type_id == kind)
    if not await session.scalar(live.where(Content.id == content_id)):
        return result
    last = not await session.scalar(live.where(Content.id != content_id).limit(1))

    # Public form names and slugs only. No draft forms, field definitions,
    # notification destinations, leads, or details of individual answers.
    start = (forms_page - 1) * FORM_PAGE_SIZE
    forms = await session.stream(
        select(Form.slug, Form.title, Form.fields)
        .where(Form.published.is_(True))
        .order_by(Form.slug)
        .execution_options(yield_per=64)
    )
    async for slug, title, fields in forms:
        matches = [field for field in fields if field["type"] == kind]
        if matches:
            blocked = last and any(field["required"] for field in matches)
            if start <= result["forms_total"] < start + FORM_PAGE_SIZE:
                result["forms"].append({"slug": slug, "title": title, "blocked": blocked})
            result["forms_total"] += 1
            result["blocked_total"] += int(blocked)
    return result
