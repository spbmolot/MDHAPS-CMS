"""Compact localized choices for typed and untyped editor relation fields."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session
from app.security.auth import require_human_user, require_permission
from app.services.editor_search import title_match

router = APIRouter(
    dependencies=[Depends(require_human_user), Depends(require_permission("content:read"))]
)


class RelationOption(BaseModel):
    type: str
    slug: str
    title: str
    status: str


class RelationPage(BaseModel):
    items: list[RelationOption]
    has_more: bool


@router.get("/relations/options")
async def options(
    session: Annotated[AsyncSession, Depends(get_session)],
    response: Response,
    content_type: str | None = Query(None, min_length=1, max_length=100),
    locale: str = Query("", max_length=10),
    q: str = Query("", max_length=200),
    page: int = Query(1, ge=1, le=10_000_000),
    limit: int = Query(20, ge=1, le=50),
) -> RelationPage:
    """Search across the collection, returning no bodies, credentials or private revisions."""
    if any("\0" in value for value in (content_type or "", locale, q)):
        raise HTTPException(422, "Invalid search")
    response.headers["Cache-Control"] = "private, no-store"
    locale_id = (
        select(Locale.id).where(Locale.code == locale, Locale.is_active.is_(True)).scalar_subquery()
    )
    source = func.coalesce(
        func.nullif(Content.fields["title"].as_string(), ""),
        func.nullif(Content.fields["name"].as_string(), ""),
        Content.slug,
    )
    label = func.coalesce(
        func.nullif(ContentTranslation.fields["title"].as_string(), ""),
        func.nullif(ContentTranslation.fields["name"].as_string(), ""),
        source,
    )
    query = (
        select(Content.content_type_id, Content.slug, Content.status, label.label("title"))
        .select_from(Content)
        .outerjoin(
            ContentTranslation,
            and_(
                ContentTranslation.content_id == Content.id,
                ContentTranslation.locale_id == locale_id,
                ContentTranslation.status == "published",
            ),
        )
    )
    if content_type:
        query = query.where(Content.content_type_id == content_type)
    if term := q.strip():
        query = query.where(await title_match(session, term, label, source, Content.slug))
    # The composite unique index makes this order stable even for identical display names.
    rows = (
        await session.execute(
            query.order_by(Content.content_type_id, Content.slug)
            .offset((page - 1) * limit)
            .limit(limit + 1)
        )
    ).all()
    return RelationPage(
        has_more=len(rows) > limit,
        items=[
            RelationOption(
                type=row.content_type_id,
                slug=row.slug,
                title=row.title[:240] if isinstance(row.title, str) else row.slug,
                status=row.status,
            )
            for row in rows[:limit]
        ],
    )
