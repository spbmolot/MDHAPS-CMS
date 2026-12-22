"""Compact public article navigation and editor activity for large catalogues."""
from bisect import insort
from datetime import UTC, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session
from app.security.auth import TokenData, require_human_user
from app.services.localization import overlay_translation_fields

router = APIRouter()
Session = Annotated[AsyncSession, Depends(get_session)]


@router.get("/admin/activity")
async def activity(
    session: Session,
    user: Annotated[TokenData, Depends(require_human_user)],
    boundary: Annotated[list[AwareDatetime] | None, Query(min_length=9, max_length=9)] = None,
) -> dict:
    """Local month start and eight local midnights delimit seven days, including DST."""
    if not any(user.can(p) for p in ("content:read", "versions:read", "translations:read")):
        raise HTTPException(403, "Content access required")
    if boundary:
        month, *days = (normalize_datetime_to_utc(value) for value in boundary)
        if month > days[6] or any(a >= b for a, b in zip(days, days[1:], strict=False)):
            raise HTTPException(422, "Invalid date boundaries")
    else:
        today = datetime.combine(utc_now().date(), time.min, UTC)
        month = today.replace(day=1)
        days = [today + timedelta(days=n) for n in range(-6, 2)]
    conditions = [Content.content_type_id == "post"]
    if not user.can("content:read"):
        conditions.append(Content.status == "published")

    def count(start, end):
        return func.count().filter(Content.updated_at >= start, Content.updated_at < end)

    stats = (
        await session.execute(
            select(
                func.count(),
                count(month, days[-1]),
                *(count(days[i], days[i + 1]) for i in range(7)),
            )
            .select_from(Content)
            .where(*conditions)
        )
    ).one()
    recent = await session.execute(
        select(
            Content.id,
            Content.slug,
            Content.status,
            Content.version,
            Content.updated_at,
            Content.fields["title"].as_string().label("title"),
        )
        .where(*conditions)
        .order_by(Content.updated_at.desc(), Content.id)
        .limit(6)
    )
    return {
        "total": stats[0],
        "month": stats[1],
        "days": list(stats[2:]),
        "items": [
            {
                "id": r.id,
                "slug": r.slug,
                "content_type_id": "post",
                "version": r.version,
                "status": r.status,
                "updated_at": normalize_datetime_to_utc(r.updated_at),
                "fields": {"title": r.title if isinstance(r.title, str) else None},
            }
            for r in recent
        ],
    }


def tags(value):
    values = (
        value if isinstance(value, list) else value.split(",") if isinstance(value, str) else []
    )
    return {v.strip() for v in values if isinstance(v, str) and v.strip()}


@router.get("/content/post/{slug}/navigation")
async def navigation(slug: str, session: Session, locale: str = Query("", max_length=10)) -> dict:
    """Resolve a post's neighbours and three related articles in publication order."""
    if "\0" in slug or "\0" in locale:
        raise HTTPException(422, "Invalid slug or locale")
    visible = (Content.content_type_id == "post", Content.status == "published")
    translated = and_(
        ContentTranslation.content_id == Content.id,
        ContentTranslation.locale_id
        == select(Locale.id).where(Locale.code == locale, Locale.is_active).scalar_subquery(),
        ContentTranslation.status == "published",
    )
    order = (
        func.coalesce(Content.published_at, Content.created_at).desc(),
        Content.created_at.desc(),
        Content.id,
    )
    candidates = (
        select(Content.id, Content.fields["tags"], ContentTranslation.fields["tags"])
        .select_from(Content)
        .outerjoin(ContentTranslation, translated)
        .where(*visible)
    )
    anchor = (await session.execute(candidates.where(Content.slug == slug))).one_or_none()
    if anchor is None:
        raise HTTPException(404, "Post not found")

    def localized_tags(row):
        return tags(overlay_translation_fields({"tags": row[1]}, {"tags": row[2]})["tags"])

    # Stable even for simultaneous releases. The window sees every published
    # article, but only the current row and its two adjacent IDs cross the wire.
    positions = (
        select(
            Content.id,
            func.lag(Content.id).over(order_by=order).label("newer"),
            func.lead(Content.id).over(order_by=order).label("older"),
        )
        .where(*visible)
        .subquery()
    )
    position = (
        await session.execute(select(positions).where(positions.c.id == anchor.id))
    ).one_or_none()
    if position is None:
        raise HTTPException(404, "Post not found")
    newer, older = position.newer, position.older
    shared = localized_tags(anchor)
    ranked = []
    if shared:
        # Retain only the best three matches. Once they match all tags, no
        # older post can outrank them. Untagged articles skip this query.
        rows = await session.stream(
            candidates.where(Content.id != anchor.id)
            .order_by(*order)
            .execution_options(yield_per=128)
        )
        try:
            i = 0
            async for row in rows:
                i += 1
                if score := len(shared & localized_tags(row)):
                    insort(ranked, (-score, i, row.id))
                    del ranked[3:]
                    if len(ranked) == 3 and -ranked[-1][0] == len(shared):
                        break
        finally:
            await rows.close()
    related = [key for _, _, key in ranked]
    ids = set(related) | {x for x in (older, newer) if x}
    cards = {}
    if ids:
        rows = await session.execute(
            select(
                Content.id,
                Content.slug,
                Content.published_at,
                Content.fields,
                ContentTranslation.fields,
            )
            .select_from(Content)
            .outerjoin(ContentTranslation, translated)
            .where(*visible, Content.id.in_(ids))
        )
        for key, name, date, original, overlay in rows:
            fields = overlay_translation_fields(original, overlay)
            names = (
                ("title", "excerpt", "author", "featured_image", "body", "content")
                if key in related
                else ("title",)
            )
            cards[key] = {
                "id": key,
                "slug": name,
                "published_at": date,
                "fields": {field: fields[field] for field in names if field in fields},
            }
    def neighbour(key):
        if key not in cards:
            return None
        card = cards[key]
        return {"slug": card["slug"], "fields": {"title": card["fields"].get("title")}}

    return {
        "newer": neighbour(newer),
        "older": neighbour(older),
        "related": [cards[key] for key in related if key in cards],
    }
