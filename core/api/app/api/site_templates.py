"""Create a page collection together in the editor's existing content transaction."""

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.content import content_type_definition, create_content
from app.config import Settings, get_settings
from app.db.core_models import Content
from app.db.session import get_session
from app.security.auth import TokenData, bearer_token, require_permission
from app.services.publication import ContentCreate, validate_fields_or_422
from app.services.themes import block_support, get_active_manifest

router = APIRouter()


class PageFields(BaseModel, extra="forbid"):
    title: str = Field(min_length=1, max_length=255)
    blocks: list[dict[str, Any]] = Field(min_length=1, max_length=40)


class PageDraft(BaseModel, extra="forbid"):
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=120)
    fields: PageFields


class DraftBatch(BaseModel, extra="forbid"):
    pages: list[PageDraft] = Field(min_length=1, max_length=12)


@router.post("/page/batch-drafts", status_code=201)
async def create_page_drafts(
    data: DraftBatch,
    background: BackgroundTasks,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:write:own")),
    token: str | None = Depends(bearer_token),
) -> dict[str, list[dict[str, str]]]:
    """No updates, scheduling or publication. Check every page before running any hooks."""
    theme, manifest = get_active_manifest(settings)
    if manifest is None:
        raise HTTPException(409, "Active theme manifest is missing")
    support = block_support(theme, manifest)
    slugs = [page.slug for page in data.pages]
    existing = await session.scalars(
        select(Content.slug).where(Content.content_type_id == "page", Content.slug.in_(slugs))
    )
    reserved = set(existing).union(support.reservedSlugs, support.locales)
    conflicts = sorted({slug for slug in slugs if slug in reserved or slugs.count(slug) > 1})
    if conflicts:
        raise HTTPException(409, {"code": "unavailable", "slugs": conflicts})

    definition = await content_type_definition(session, settings, "page")
    for page in data.pages:
        fields = validate_fields_or_422(definition, page.fields.model_dump())
        support.check_page(page.slug, fields)

    # Reuse the usual plugin, revision, audit and delivery paths. They flush into
    # this session; get_session commits once, after all pages have succeeded.
    items = []
    for page in data.pages:
        try:
            result = await create_content(
                content_type="page",
                data=ContentCreate(
                    content_type_id="page", slug=page.slug, fields=page.fields.model_dump()
                ),
                background=background,
                http_request=request,
                session=session,
                settings=settings,
                current_user=current_user,
                token=token,
            )
        except IntegrityError as exc:
            # A concurrent creator can win after the preflight. The unique
            # content-type/slug index protects existing rows in this race.
            raise HTTPException(409, {"code": "conflict", "slugs": [page.slug]}) from exc
        support.check_page(page.slug, result.fields)
        items.append({"slug": result.slug, "status": result.status})
    return {"items": items}
