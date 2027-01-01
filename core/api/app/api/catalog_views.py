"""Compact public cards, article navigation and editor activity for large catalogues."""
from collections import Counter
from datetime import UTC, datetime, time, timedelta
from functools import lru_cache
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import ColumnElement, Select, and_, bindparam, func, or_, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session
from app.db.tag_index import matching_tags, tag_index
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


def _live_translation(locale: str | ColumnElement[str] | None):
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


def _known_posts(sqlite: bool):
    # All IDs came from a published-post query. Recheck visibility before
    # returning data. Without the hint, SQLite often scans all published
    # posts instead of seeking the few IDs by primary key.
    ids = bindparam("post_ids", expanding=True)
    if sqlite:
        return and_(
            Content.id.in_(ids),
            func.likely(Content.content_type_id == "post"),
            func.likely(Content.status == "published"),
        )
    return and_(Content.id.in_(ids), _PUBLISHED_POST)


def _post_order(date, created, key, newer=False):
    if newer:
        return date.asc(), created.asc(), key.desc()
    return date.desc(), created.desc(), key.asc()


def _post_slice(size, *, anchor=None, newer=False, include_order=False):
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
            # Reference the single outer post directly. A second FROM
            # for the anchor can make PostgreSQL walk the date index from
            # its beginning and apply the boundary as a join filter.
            rows = rows.where(boundary, or_(date != anchor.c.date, tie)).correlate(anchor)
        # Keep the complete composite order on both branches. Although every
        # undated post has the same NULL publication date, dropping this key
        # lets PostgreSQL scan the entire editor index looking for missing dates.
        order = _post_order(Content.published_at, Content.created_at, Content.id, newer)
        branch = rows.order_by(*order).limit(size).subquery()
        branches.append(select(branch))
    merged = union_all(*branches).subquery()
    order = _post_order(merged.c.date, merged.c.created_at, merged.c.id, newer)
    return select(merged if include_order else merged.c.id).order_by(*order).limit(size)


class _NavigationQueries(NamedTuple):
    anchor: Select
    recent_tags: Select
    cards: Select


@lru_cache(maxsize=2)
def _navigation_queries(sqlite: bool) -> _NavigationQueries:
    """Share only SQL expression trees. Every request reads live rows with its own parameters."""
    translated = _live_translation(bindparam("target_locale"))
    candidates = (
        select(
            Content.id,
            Content.fields["tags"].label("original"),
            ContentTranslation.fields["tags"].label("translated"),
        )
        .select_from(Content)
        .outerjoin(ContentTranslation, translated)
    )
    current = (
        candidates.where(_PUBLISHED_POST, Content.slug == bindparam("target_slug"))
        .add_columns(
            func.coalesce(Content.published_at, Content.created_at).label("date"),
            Content.created_at,
        )
        .cte()
    )
    # Keep comparison in SQL, including SQLite timestamps with mixed precision.
    anchor = select(
        current,
        _post_slice(1, anchor=current, newer=True).scalar_subquery().label("newer"),
        _post_slice(1, anchor=current).scalar_subquery().label("older"),
    )
    known = _known_posts(sqlite)
    cards = (
        select(
            Content.id,
            Content.slug,
            Content.published_at,
            Content.fields,
            ContentTranslation.fields,
        )
        .select_from(Content)
        .outerjoin(ContentTranslation, translated)
        .where(known)
    )
    # Apply both bounded index scans before joining tags. The outer query
    # must restore the total order even if the join changes the row order.
    recent = _post_slice(_TAG_BATCH + 1, include_order=True).subquery()
    recent_tags = candidates.join(recent, Content.id == recent.c.id).order_by(
        *_post_order(recent.c.date, recent.c.created_at, recent.c.id)
    )
    return _NavigationQueries(anchor=anchor, recent_tags=recent_tags, cards=cards)


def _localized_tags(row):
    return tags(
        overlay_translation_fields({"tags": row.original}, {"tags": row.translated})["tags"]
    )


async def _related(session, queries: _NavigationQueries, anchor, locale):
    shared = _localized_tags(anchor)
    if not shared:
        return []

    # The recent prefix bounds JSON decoding, even for a tag unique to the anchor.
    rows = await session.execute(queries.recent_tags, {"target_locale": locale})
    recent = []
    ranked = []
    frequency = Counter()
    for position, row in enumerate(rows):
        recent.append(row.id)
        if row.id == anchor.id:
            continue
        matches = shared & _localized_tags(row)
        if matches:
            frequency.update(matches)
            ranked.append((-len(matches), position, row.id))
    ranked.sort()
    del ranked[3:]

    floor = -ranked[-1][0] if len(ranked) == 3 else 0
    if len(recent) > _TAG_BATCH and floor < len(shared):
        # Older ties always lose. A challenger must match at least one tag
        # outside ANY set of 'floor' tags. Drop the most frequent ones from
        # the index probe, never from the score. E.g. garden + unique seeks
        # only 'unique' instead of looking up every article about gardens.
        probes = shared.difference(tag for tag, _ in frequency.most_common(floor))
        seeds = (
            matching_tags(
                select(Content.id, tag_index.c.locale_id)
                .select_from(Content)
                .where(_PUBLISHED_POST, Content.id != anchor.id, Content.id.not_in(recent)),
                probes,
                locale,
            )
            .distinct()
            .subquery()
        )
        idx = tag_index.alias("points")
        score = func.count().label("score")
        archive = (
            select(Content.id, score)
            .select_from(seeds)
            .join(Content, Content.id == seeds.c.id)
            .join(idx, and_(idx.c.content_id == seeds.c.id, idx.c.locale_id == seeds.c.locale_id))
            .where(idx.c.tag.in_(shared))
            .group_by(Content.id, Content.published_at, Content.created_at)
            .having(func.count() > floor)
            .order_by(
                score.desc(),
                *_post_order(
                    func.coalesce(Content.published_at, Content.created_at),
                    Content.created_at,
                    Content.id,
                ),
            )
            .limit(3)
        )
        for position, row in enumerate(await session.execute(archive), len(recent)):
            ranked.append((-row.score, position, row.id))
        ranked.sort()
    return [key for _, _, key in ranked[:3]]


@router.get("/content/post/{slug}/navigation")
async def navigation(slug: str, session: Session, locale: str = Query("", max_length=10)) -> dict:
    """Resolve a post's neighbours and three related articles in publication order."""
    if "\0" in slug or "\0" in locale:
        raise HTTPException(422, "Invalid slug or locale")
    queries = _navigation_queries(session.get_bind().dialect.name == "sqlite")
    anchor = (
        await session.execute(queries.anchor, {"target_slug": slug, "target_locale": locale})
    ).one_or_none()
    if anchor is None:
        raise HTTPException(404, "Post not found")
    newer, older = anchor.newer, anchor.older
    related = await _related(session, queries, anchor, locale)
    ids = set(related) | {x for x in (older, newer) if x}
    cards = {}
    if ids:
        rows = await session.execute(
            queries.cards, {"post_ids": list(ids), "target_locale": locale}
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
