"""Compact public cards, article navigation and editor activity for large catalogues."""
from bisect import insort
from datetime import UTC, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session
from app.security.auth import TokenData, require_human_user
from app.services.localization import overlay_translation_fields
from app.services.studio import localized_fields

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


def _live_translation(locale: str | None):
    return and_(
        ContentTranslation.content_id == Content.id,
        ContentTranslation.locale_id
        == select(Locale.id).where(Locale.code == locale, Locale.is_active).scalar_subquery(),
        ContentTranslation.status == "published",
    )


ServiceSlug = Annotated[str, Field(max_length=255, pattern=r"^[a-z0-9]+(-+[a-z0-9]+)*$")]


class ServiceSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slugs: list[ServiceSlug] = Field(min_length=1, max_length=100)
    locale: str | None = Field(None, pattern=r"^[a-z]{2}$")


class ServiceCard(BaseModel):
    slug: str
    title: str
    duration: str


class ServiceCards(BaseModel):
    items: list[ServiceCard | None]


@router.post("/public/studio/services")
async def service_cards(data: ServiceSelection, session: Session) -> ServiceCards:
    """One public snapshot in request order. Unpublished and absent items both return null."""
    rows = await session.execute(
        select(Content.slug, Content.fields, ContentTranslation.fields)
        .select_from(Content)
        .outerjoin(ContentTranslation, _live_translation(data.locale))
        .where(
            Content.content_type_id == "service",
            Content.status == "published",
            Content.slug.in_(set(data.slugs)),
        )
    )
    cards = {}
    for slug, original, translated in rows:
        fields = localized_fields("service", original, translated, data.locale)
        title, duration = fields.get("title"), fields.get("duration")
        cards[slug] = ServiceCard(
            slug=slug,
            title=title if isinstance(title, str) else slug,
            duration=duration if isinstance(duration, str) else "",
        )
    return ServiceCards(items=[cards.get(slug) for slug in data.slugs])


_PUBLISHED_POST = and_(Content.content_type_id == "post", Content.status == "published")
_TAG_BATCH = 128


def _post_order(date, created, key, newer=False):
    if newer:
        return date.asc(), created.asc(), key.desc()
    return date.desc(), created.desc(), key.asc()


def _post_slice(size, *, anchor=None, newer=False):
    """Merge two bounded index ranges in COALESCE(published_at, created_at) order."""
    # A single ORDER BY COALESCE cannot seek on either timestamp index.
    # A post without a publication date belongs to the created_at range only.
    branches = []
    for missing in (False, True):
        date = Content.created_at if missing else Content.published_at
        rows = select(Content.id, date.label("date"), Content.created_at).where(
            _PUBLISHED_POST,
            Content.published_at.is_(None) if missing else Content.published_at.is_not(None),
        )
        if anchor is not None:
            # Include the boundary date in the index lookup, then resolve ties
            # in the opposite directions for created_at and the stable ID.
            if newer:
                boundary = date >= anchor.c.date
                tie = or_(
                    Content.created_at > anchor.c.created_at,
                    and_(Content.created_at == anchor.c.created_at, Content.id < anchor.c.id),
                )
            else:
                boundary = date <= anchor.c.date
                tie = or_(
                    Content.created_at < anchor.c.created_at,
                    and_(Content.created_at == anchor.c.created_at, Content.id > anchor.c.id),
                )
            rows = rows.where(boundary, or_(date != anchor.c.date, tie))
        order = _post_order(date, Content.created_at, Content.id, newer)
        branch = rows.order_by(*(order[1:] if missing else order)).limit(size).subquery()
        branches.append(select(branch))
    merged = union_all(*branches).subquery()
    order = _post_order(merged.c.date, merged.c.created_at, merged.c.id, newer)
    return select(merged.c.id).order_by(*order).limit(size)


def _localized_tags(row):
    return tags(
        overlay_translation_fields({"tags": row.original}, {"tags": row.translated})["tags"]
    )


async def _related(session, candidates, anchor):
    shared = _localized_tags(anchor)
    if not shared:
        return []

    ranked = []

    def consider(row, position):
        if score := len(shared & _localized_tags(row)):
            insort(ranked, (-score, position, row.id))
            del ranked[3:]

    # Apply the limit to IDs before joining translations or extracting JSON.
    # Fetch one extra ID in case the anchor is among the newest articles.
    recent = (await session.execute(_post_slice(_TAG_BATCH + 1))).scalars().all()
    positions = {key: i for i, key in enumerate(recent) if key != anchor.id}
    if positions:
        rows = await session.execute(candidates.where(Content.id.in_(list(positions))))
        for row in rows:
            consider(row, positions[row.id])

    # Only a perfect top three can rule out a better match in the archive.
    if len(recent) > _TAG_BATCH and (len(ranked) < 3 or -ranked[-1][0] < len(shared)):
        # One linear pass, with publication ranks computed on narrow keys.
        # Never paginate with OFFSET or sort the joined translation payload.
        older = (
            select(
                Content.id,
                func.row_number()
                .over(
                    order_by=_post_order(
                        func.coalesce(Content.published_at, Content.created_at),
                        Content.created_at,
                        Content.id,
                    )
                )
                .label("position"),
            )
            .where(_PUBLISHED_POST, Content.id != anchor.id, Content.id.not_in(recent))
            .subquery()
        )
        rows = await session.stream(
            candidates.join(older, older.c.id == Content.id)
            .add_columns(older.c.position)
            .execution_options(yield_per=512)
        )
        try:
            async for row in rows:
                consider(row, len(recent) + row.position)
        finally:
            await rows.close()
    return [key for _, _, key in ranked]


@router.get("/content/post/{slug}/navigation")
async def navigation(slug: str, session: Session, locale: str = Query("", max_length=10)) -> dict:
    """Resolve a post's neighbours and three related articles in publication order."""
    if "\0" in slug or "\0" in locale:
        raise HTTPException(422, "Invalid slug or locale")
    translated = _live_translation(locale)
    candidates = (
        select(
            Content.id,
            Content.fields["tags"].label("original"),
            ContentTranslation.fields["tags"].label("translated"),
        )
        .select_from(Content)
        .outerjoin(ContentTranslation, translated)
        .where(_PUBLISHED_POST)
    )
    current = (
        candidates.where(Content.slug == slug)
        .add_columns(
            func.coalesce(Content.published_at, Content.created_at).label("date"),
            Content.created_at,
        )
        .cte()
    )
    # Keep comparison in SQL, including SQLite timestamps with mixed precision.
    anchor = (
        await session.execute(
            select(
                current,
                _post_slice(1, anchor=current, newer=True).scalar_subquery().label("newer"),
                _post_slice(1, anchor=current).scalar_subquery().label("older"),
            )
        )
    ).one_or_none()
    if anchor is None:
        raise HTTPException(404, "Post not found")
    newer, older = anchor.newer, anchor.older
    related = await _related(session, candidates, anchor)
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
            .where(_PUBLISHED_POST, Content.id.in_(ids))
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
