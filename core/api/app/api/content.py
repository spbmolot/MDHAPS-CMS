"""Content API endpoints"""

import copy
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.config import Settings, get_settings
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content
from app.db.models.content_version import ContentVersion
from app.db.models.translation import ContentTranslation, Locale
from app.db.repositories.content import ContentRepository
from app.db.session import get_session
from app.security.auth import (
    TokenData,
    bearer_token,
    get_current_user_optional,
    require_permission,
)
from app.services.audit import record_audit, request_ip
from app.services.editorial_policy import check_direct_release
from app.services.events import emit_content_event
from app.services.localization import overlay_translation_fields
from app.services.plugins import Caller, run_before_hook
from app.services.publication import (
    ContentCreate,
    ContentUpdate,
    cancel_consumed_manual_schedule,
    prepare_fields_for_write,
    release_schedule,
    requires_publisher,
    requires_release,
)
from app.services.search_indexer import content_to_dict
from app.services.studio import localized_fields
from app.services.themes import check_page_release

router = APIRouter()

PREVIEW_TOKEN_TTL = timedelta(minutes=30)


def version_conflict() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "version_conflict",
            "message": "This content has changed. Compare your edits with the latest version.",
        },
    )


def check_version(content: Content, expected_version: int | None) -> None:
    """Reject a stale editor before running any plugin hooks."""
    if expected_version is not None and content.version != expected_version:
        raise version_conflict()


async def flush_content_change(session: AsyncSession) -> None:
    """The ORM checks the original version atomically, even for legacy clients."""
    try:
        await session.flush()
    except StaleDataError as exc:
        # get_session rolls back all changes, including audit and history.
        raise version_conflict() from exc


def snapshot_version(
    session: AsyncSession,
    content: Content,
    *,
    change_type: str,
    user_id: str | None,
    summary: str | None = None,
) -> None:
    """Record a ContentVersion snapshot of the content's current state.

    Called on every mutation (create/update/publish/unpublish) so the version
    history is complete and restore always has data to work with.
    """
    session.add(
        ContentVersion(
            content_id=content.id,
            version=content.version,
            content_type_id=content.content_type_id,
            slug=content.slug,
            status=content.status,
            fields=content.fields or {},
            meta=content.meta,
            change_type=change_type,
            change_summary=summary,
            created_by=user_id,
        )
    )


def can_see_drafts(user: TokenData | None) -> bool:
    return user is not None and user.can("content:read")


def ensure_can_publish(user: TokenData) -> None:
    if not user.can("content:publish"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Publishing or scheduling requires content:publish",
        )


class ContentResponse(BaseModel):
    """Schema for content response"""
    id: str
    content_type_id: str
    slug: str
    status: str
    version: int
    fields: dict[str, Any]
    meta: dict[str, Any] | None
    published_at: datetime | None
    publish_at: datetime | None
    unpublish_at: datetime | None
    created_at: datetime
    updated_at: datetime
    created_by: str
    updated_by: str


class PublishedTranslation(BaseModel):
    locale_code: str
    status: Literal["published"]
    fields: dict[str, Any]
    meta: dict[str, Any] | None


class ContentDetailResponse(ContentResponse):
    """Only active, published translations, never a list of editorial drafts."""
    published_locales: list[str] = Field(default_factory=list)
    published_translation: PublishedTranslation | None = None


class ContentListResponse(BaseModel):
    """Schema for paginated content list"""
    items: list[ContentResponse]
    total: int
    page: int
    limit: int
    pages: int


class ContentPreviewTokenResponse(BaseModel):
    """Schema for a content preview token"""
    preview_token: str
    expires_at: datetime


def content_to_response(content: Content) -> ContentResponse:
    """Convert Content model to response schema"""
    return ContentResponse(
        id=content.id,
        content_type_id=content.content_type_id,
        slug=content.slug,
        status=content.status,
        version=content.version,
        fields=content.fields or {},
        meta=content.meta,
        published_at=content.published_at,
        publish_at=normalize_datetime_to_utc(content.publish_at),
        unpublish_at=normalize_datetime_to_utc(content.unpublish_at),
        created_at=content.created_at,
        updated_at=content.updated_at,
        created_by=content.created_by,
        updated_by=content.updated_by,
    )


def audit_content_snapshot(content: Content) -> dict[str, Any]:
    """The auditable state of a content row; secrets inside it are redacted centrally."""
    return {
        "content_type_id": content.content_type_id,
        "slug": content.slug,
        "status": content.status,
        "version": content.version,
        "fields": copy.deepcopy(content.fields or {}),
        "meta": copy.deepcopy(content.meta),
        "published_at": content.published_at,
        "publish_at": content.publish_at,
        "unpublish_at": content.unpublish_at,
    }


def audit_scalar_changes(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """old/new pairs for scalar content attributes that changed."""
    changes = {}
    for key in ("content_type_id", "slug", "status", "version", "published_at", "publish_at", "unpublish_at"):
        if before.get(key) != after.get(key):
            changes[key] = {"old": before.get(key), "new": after.get(key)}
    return changes


def audit_mapping_changes(before: dict[str, Any] | None, after: dict[str, Any] | None) -> dict[str, Any]:
    """Per-key old/new pairs for fields/meta rather than one opaque JSON blob."""
    before = before or {}
    after = after or {}
    return {
        key: {"old": before.get(key), "new": after.get(key)}
        for key in sorted(set(before) | set(after))
        if before.get(key) != after.get(key)
    }


def audit_content_changes(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    changes = audit_scalar_changes(before, after)
    field_changes = audit_mapping_changes(before.get("fields"), after.get("fields"))
    if field_changes:
        changes["fields"] = field_changes
    meta_changes = audit_mapping_changes(before.get("meta"), after.get("meta"))
    if meta_changes:
        changes["meta"] = meta_changes
    return changes


def create_content_preview_token(
    content_type: str,
    slug: str,
    settings: Settings,
    *, content_id: str, revision: str | None = None,
) -> tuple[str, datetime]:
    """Create a short-lived token that may read exactly this draft."""
    now = datetime.now(UTC)
    expires_at = now + PREVIEW_TOKEN_TTL
    payload = {
        "type": content_type,
        "slug": slug,
        "typ": "content_preview",
        "content_id": content_id,
        "revision": revision,
        "iat": now,
        "exp": expires_at,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm), expires_at


def _preview_claims(
    token: str,
    content_type: str,
    slug: str,
    settings: Settings,
) -> dict | None:
    """Validate a preview token without turning validation failures into auth errors."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["content_id", "iat", "exp"]},
        )
    except jwt.PyJWTError:
        return None
    if (
        payload.get("typ") == "content_preview"
        and payload.get("type") == content_type
        and payload.get("slug") == slug
    ):
        return payload
    return None


def content_preview_token_allows(
    token: str, content: Content, settings: Settings, *, allow_revision: bool = True
) -> bool:
    claims = _preview_claims(token, content.content_type_id, content.slug, settings)
    return bool(
        claims
        and claims.get("content_id") == content.id
        and (allow_revision or not claims.get("revision"))
    )


async def preview_revision(session, token, content, settings):
    claims = token and _preview_claims(token, content.content_type_id, content.slug, settings)
    if not claims or claims.get("content_id") != content.id or not claims.get("revision"):
        return None
    from app.db.models.editorial import EditorialRevision
    row = await session.get(EditorialRevision, claims["revision"])
    if not row or row.content_id != content.id:
        raise HTTPException(404, "Revision not found")
    return row


@router.get("/{content_type}", response_model=ContentListResponse)
async def get_content_list(
    content_type: str,
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=1000, description="Items per page"),
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    tag: str | None = Query(None, max_length=100, description="Exact tag, case-sensitive"),
    locale: str | None = Query(None, max_length=10, description="Overlay published translations when available"),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData | None = Depends(get_current_user_optional),
) -> ContentListResponse:
    """
    Get paginated content list by type.
    Public endpoint returns only published content.
    Reading drafts requires content:read.
    """
    content_repo = ContentRepository(session)
    skip = (page - 1) * limit

    if not can_see_drafts(current_user):
        status_filter = "published"

    tag = tag.strip() if tag else None
    if tag:
        items, total = await content_repo.tagged_page(
            content_type, status_filter, tag, locale, skip, limit
        )
    else:
        items = await content_repo.get_by_type(
            content_type_id=content_type,
            status=status_filter,
            skip=skip,
            limit=limit,
        )
        total = await content_repo.count_by_type(content_type, status_filter)

    entries = [content_to_response(item) for item in items]
    if locale and entries:
        # One translation query per page, including only live material. Do not
        # assign the merged fields back to ORM rows or filter after pagination.
        live = {item.id: item for item in entries if item.status == "published"}
        if live:
            rows = await session.execute(
                select(ContentTranslation.content_id, ContentTranslation.fields)
                .join(Locale, Locale.id == ContentTranslation.locale_id)
                .where(
                    ContentTranslation.content_id.in_(live),
                    ContentTranslation.status == "published",
                    Locale.code == locale,
                    Locale.is_active.is_(True),
                )
            )
            for content_id, fields in rows:
                item = live[content_id]
                item.fields = overlay_translation_fields(item.fields, fields)

    return ContentListResponse(
        items=entries,
        total=total,
        page=page,
        limit=limit,
        pages=(total + limit - 1) // limit if total > 0 else 0,
    )


@router.post("/{content_type}/{slug}/preview-token", response_model=ContentPreviewTokenResponse)
async def create_preview_token(
    content_type: str,
    slug: str,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:preview")),
) -> ContentPreviewTokenResponse:
    """Create a short-lived anonymous preview token for exactly this content item."""
    content_repo = ContentRepository(session)
    content = await content_repo.get_by_slug(content_type, slug)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    token, expires_at = create_content_preview_token(content_type, slug, settings, content_id=content.id)
    return ContentPreviewTokenResponse(preview_token=token, expires_at=expires_at)


async def _published_translations(
    session: AsyncSession, response: ContentDetailResponse, requested: str | None
) -> None:
    live = (
        select(Locale.code)
        .join(ContentTranslation, Locale.id == ContentTranslation.locale_id)
        .where(
            ContentTranslation.content_id == response.id,
            ContentTranslation.status == "published",
            Locale.is_active,
        )
        .order_by(Locale.code)
    )
    if requested is None:
        response.published_locales = list(await session.scalars(live))
        return

    # Read only the selected language's body alongside the alternate URLs.
    # Recheck publication on the same snapshot as the translated text.
    selected = Locale.code == requested
    rows = await session.execute(
        live.join(Content, Content.id == ContentTranslation.content_id)
        .where(Content.status == "published", Content.slug == response.slug)
        .add_columns(
            case((selected, ContentTranslation.fields)),
            case((selected, ContentTranslation.meta)),
        )
    )
    for code, fields, meta in rows:
        response.published_locales.append(code)
        if code == requested and fields is not None:
            response.published_translation = PublishedTranslation(
                locale_code=code, status="published", fields=fields, meta=meta
            )


@router.get(
    "/{content_type}/{slug}",
    response_model=ContentDetailResponse,
    response_model_exclude_unset=True,
)
async def get_content_by_slug(
    content_type: str,
    slug: str,
    draft_token: str | None = Query(None),
    studio_locale: str | None = Query(None, pattern="^[a-z]{2}$"),
    include_translation: str | None = Query(
        None,
        pattern="^[a-z]{2}(-[A-Z]{2})?$",
        description="Include one active published translation for a public post or page.",
    ),
    require_preview: bool = Query(False),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData | None = Depends(get_current_user_optional),
) -> ContentDetailResponse:
    """
    Get single content by slug.
    Public endpoint returns only published content.
    """
    content_repo = ContentRepository(session)
    content = await content_repo.get_by_slug(content_type, slug)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    preview = bool(draft_token and content_preview_token_allows(draft_token, content, settings))
    if not preview and (require_preview or (not can_see_drafts(current_user) and content.status != "published")):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    revision = await preview_revision(session, draft_token, content, settings) if preview else None
    response = ContentDetailResponse.model_validate(content_to_response(content), from_attributes=True)
    if revision:
        response.fields = revision.data["fields"]
        response.meta = revision.data["meta"]
        response.status = "draft"
    # Keep the list present on drafts and previews, as in earlier versions.
    response.published_locales = []
    if content.status == "published" and not draft_token:
        requested = include_translation if content_type in {"page", "post"} else None
        await _published_translations(session, response, requested)
    if content_type == "service" and studio_locale:
        translated = None
        if preview or studio_locale in response.published_locales:
            # A revision can include a pending translation. For missing parts it
            # must use only the public fallback, never an unrelated draft.
            row = (await session.execute(
                select(Locale.id, ContentTranslation.fields, ContentTranslation.meta)
                .outerjoin(
                    ContentTranslation,
                    (ContentTranslation.locale_id == Locale.id)
                    & (ContentTranslation.content_id == content.id)
                    & ((ContentTranslation.status == "published") | (preview and not revision)),
                )
                .where(Locale.is_active, Locale.code == studio_locale)
            )).one_or_none()
            if row:
                part = revision.data["translations"].get(studio_locale) if revision else None
                if part and part["locale_id"] == row[0]:
                    translated, response.meta = part["fields"], part["meta"]
                elif row[1] is not None:
                    translated, response.meta = row[1], row[2]
        response.fields = localized_fields(content_type, response.fields, translated, studio_locale)
    return response


async def plugins_before_save(
    session: AsyncSession,
    caller: Caller,
    *,
    content_type: str,
    slug: str,
    status_: str,
    fields: dict[str, Any],
    meta: dict[str, Any] | None,
    previous: Content | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """content.beforeSave: plugins may change fields and meta, or refuse the save."""
    draft = await run_before_hook(
        session,
        "content.beforeSave",
        {
            "contentType": content_type,
            "slug": slug,
            "status": status_,
            "fields": fields or {},
            "meta": meta,
            "isNew": previous is None,
            "previous": None if previous is None else {
                "slug": previous.slug,
                "status": previous.status,
                "fields": previous.fields or {},
            },
        },
        caller,
    )
    new_fields, new_meta = draft.get("fields"), draft.get("meta")
    if not isinstance(new_fields, dict) or not (new_meta is None or isinstance(new_meta, dict)):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A plugin returned invalid fields or meta, the change was not saved",
        )
    return new_fields, new_meta


def requested_content_type(path_type: str, body_type: str | None) -> str:
    """The path is authoritative; a body type is allowed only when it agrees."""
    if body_type is not None and body_type != path_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"content_type_id '{body_type}' does not match path content type '{path_type}'",
        )
    return path_type


async def content_type_definition(session: AsyncSession, settings: Settings, name: str) -> dict[str, Any]:
    """Stored+plugin type definition used to validate content being saved."""
    from app.api.content_types import type_for_write  # noqa: PLC0415 - avoids an import cycle

    type_definition = await type_for_write(session, settings, name)
    if type_definition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content type '{name}' not found",
        )
    return type_definition


@router.post("/{content_type}", response_model=ContentResponse, status_code=status.HTTP_201_CREATED)
async def create_content(
    content_type: str,
    data: ContentCreate,
    background: BackgroundTasks,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:write:own")),
    token: str | None = Depends(bearer_token),
) -> ContentResponse:
    """
    Create new content.
    Requires at least content:write:own for drafts and content:publish for scheduled or live entries.
    """
    if requires_publisher(data.status, data.publish_at, data.unpublish_at):
        ensure_can_publish(current_user)

    effective_type = requested_content_type(content_type, data.content_type_id)
    type_definition = await content_type_definition(session, settings, effective_type)
    content_repo = ContentRepository(session)

    # Check if slug already exists
    if await content_repo.slug_exists(effective_type, data.slug):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slug '{data.slug}' already exists for content type '{effective_type}'",
        )

    publish_at, unpublish_at = release_schedule(data.status, data.publish_at, data.unpublish_at)
    if requires_release(data.status, publish_at):
        await check_direct_release(session)

    fields, meta = await plugins_before_save(
        session, Caller(current_user, token),
        content_type=effective_type, slug=data.slug, status_=data.status, fields=data.fields, meta=data.meta,
    )
    fields = prepare_fields_for_write(type_definition, fields)

    if requires_release(data.status, publish_at):
        await check_page_release(session, effective_type, fields, slug=data.slug)

    content = Content(
        id=str(uuid4()),
        content_type_id=effective_type,
        slug=data.slug,
        status=data.status,
        version=1,
        fields=fields,
        meta=meta,
        created_by=current_user.user_id,
        updated_by=current_user.user_id,
        published_at=utc_now() if data.status == "published" else None,
        publish_at=publish_at,
        unpublish_at=unpublish_at,
    )

    session.add(content)
    await session.flush()
    await session.refresh(content)

    snapshot_version(session, content, change_type="create", user_id=current_user.user_id)
    record_audit(
        session,
        current_user,
        "content.create",
        "content",
        content.id,
        payload=audit_content_snapshot(content),
        ip=request_ip(http_request),
    )
    await session.flush()

    await emit_content_event(session, background, WebhookEvent.CONTENT_CREATED, content)
    return content_to_response(content)


@router.put("/{content_type}/{slug}", response_model=ContentResponse)
async def update_content(
    content_type: str,
    slug: str,
    data: ContentUpdate,
    background: BackgroundTasks,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:write:own")),
    token: str | None = Depends(bearer_token),
) -> ContentResponse:
    """
    Update existing content.
    Requires at least content:write:own for drafts and content:publish for scheduled or live entries.
    """
    type_definition = await content_type_definition(session, settings, content_type)
    content_repo = ContentRepository(session)
    content = await content_repo.get_by_slug(content_type, slug)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    if not current_user.can("content:write") and content.created_by != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can edit only your own drafts",
        )

    # Editing a published or queued draft also changes what readers see.
    if requires_publisher(content.status, content.publish_at, content.unpublish_at) or requires_publisher(
        data.status, data.publish_at, data.unpublish_at
    ):
        ensure_can_publish(current_user)

    check_version(content, data.expected_version)
    previous_status, previous_slug = content.status, content.slug
    before_audit = audit_content_snapshot(content)

    # Check if new slug already exists (if changing slug)
    if data.slug and data.slug != content.slug:
        if await content_repo.slug_exists(content_type, data.slug, exclude_id=content.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Slug '{data.slug}' already exists",
            )

    next_publish_at = (
        data.publish_at if "publish_at" in data.model_fields_set else content.publish_at
    )
    next_unpublish_at = (
        data.unpublish_at if "unpublish_at" in data.model_fields_set else content.unpublish_at
    )
    next_status = data.status if data.status is not None else content.status
    next_publish_at, next_unpublish_at = release_schedule(
        next_status, next_publish_at, next_unpublish_at
    )

    if requires_release(next_status, next_publish_at):
        await check_direct_release(session)

    merged_fields = dict(content.fields or {})
    if data.fields is not None:
        merged_fields.update(data.fields)

    fields, meta = await plugins_before_save(
        session, Caller(current_user, token),
        content_type=content_type,
        slug=data.slug or content.slug,
        status_=data.status or content.status,
        fields=merged_fields,
        meta=data.meta if data.meta is not None else content.meta,
        previous=content,
    )
    fields = prepare_fields_for_write(type_definition, fields, previous=content.fields)

    if requires_release(next_status, next_publish_at):
        await check_page_release(session, content_type, fields, content.id, slug=data.slug or content.slug)
    if data.slug:
        content.slug = data.slug
    content.fields = fields
    content.meta = meta
    content.publish_at = next_publish_at
    content.unpublish_at = next_unpublish_at

    if data.status is not None:
        content.status = data.status
        if data.status == "published" and not content.published_at:
            content.published_at = utc_now()
        if data.status != previous_status:
            cancel_consumed_manual_schedule(content, data.status)

    content.updated_by = current_user.user_id
    content.version += 1
    await flush_content_change(session)
    await session.refresh(content)

    snapshot_version(session, content, change_type="update", user_id=current_user.user_id)
    after_audit = audit_content_snapshot(content)
    record_audit(
        session,
        current_user,
        "content.update",
        "content",
        content.id,
        payload={**after_audit, "changes": audit_content_changes(before_audit, after_audit)},
        ip=request_ip(http_request),
    )
    await session.flush()

    await emit_content_event(
        session,
        background,
        WebhookEvent.CONTENT_UPDATED,
        content,
        previous_status=previous_status,
        previous_slug=previous_slug,
    )
    return content_to_response(content)


@router.delete("/{content_type}/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content(
    content_type: str,
    slug: str,
    background: BackgroundTasks,
    http_request: Request,
    expected_version: int | None = Query(None, ge=1),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content:delete")),
    token: str | None = Depends(bearer_token),
) -> None:
    """
    Delete content.
    Requires content:delete.
    """
    content_repo = ContentRepository(session)
    content = await content_repo.get_by_slug(content_type, slug)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    check_version(content, expected_version)
    await run_before_hook(session, "content.beforeDelete", content_to_dict(content), Caller(current_user, token))
    record_audit(
        session,
        current_user,
        "content.delete",
        "content",
        content.id,
        payload=audit_content_snapshot(content),
        ip=request_ip(http_request),
    )
    await session.delete(content)
    await flush_content_change(session)
    await emit_content_event(session, background, WebhookEvent.CONTENT_DELETED, content)


@router.post("/{content_type}/{slug}/publish", response_model=ContentResponse)
async def publish_content(
    content_type: str,
    slug: str,
    background: BackgroundTasks,
    http_request: Request,
    expected_version: int | None = Query(None, ge=1),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:publish")),
    token: str | None = Depends(bearer_token),
) -> ContentResponse:
    """
    Publish content.
    Requires content:publish.
    """
    content_repo = ContentRepository(session)
    content = await content_repo.get_by_slug(content_type, slug)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    check_version(content, expected_version)
    await check_direct_release(session)
    before_audit = audit_content_snapshot(content)
    type_definition = await content_type_definition(session, settings, content_type)
    fields, content.meta = await plugins_before_save(
        session, Caller(current_user, token),
        content_type=content_type, slug=content.slug, status_="published",
        fields=content.fields, meta=content.meta, previous=content,
    )
    content.fields = prepare_fields_for_write(type_definition, fields, previous=content.fields)
    await check_page_release(session, content_type, content.fields, content.id, slug=content.slug)
    content.status = "published"
    content.published_at = utc_now()
    cancel_consumed_manual_schedule(content, "published")
    content.version += 1
    content.updated_by = current_user.user_id
    await flush_content_change(session)
    await session.refresh(content)

    snapshot_version(session, content, change_type="publish", user_id=current_user.user_id)
    after_audit = audit_content_snapshot(content)
    record_audit(
        session,
        current_user,
        "content.publish",
        "content",
        content.id,
        payload={**after_audit, "changes": audit_content_changes(before_audit, after_audit)},
        ip=request_ip(http_request),
    )
    await session.flush()

    await emit_content_event(session, background, WebhookEvent.CONTENT_PUBLISHED, content)
    return content_to_response(content)


@router.post("/{content_type}/{slug}/unpublish", response_model=ContentResponse)
async def unpublish_content(
    content_type: str,
    slug: str,
    background: BackgroundTasks,
    http_request: Request,
    expected_version: int | None = Query(None, ge=1),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("content:publish")),
    token: str | None = Depends(bearer_token),
) -> ContentResponse:
    """
    Unpublish content (set to draft).
    Requires content:publish.
    """
    content_repo = ContentRepository(session)
    content = await content_repo.get_by_slug(content_type, slug)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    check_version(content, expected_version)
    before_audit = audit_content_snapshot(content)
    fields, meta = await plugins_before_save(
        session, Caller(current_user, token),
        content_type=content_type, slug=content.slug, status_="draft",
        fields=content.fields, meta=content.meta, previous=content,
    )
    # Taking down a legacy page remains possible after a schema change.
    # A plugin that rewrites its fields must still return a valid layout.
    if fields != content.fields:
        definition = await content_type_definition(session, settings, content_type)
        content.fields = prepare_fields_for_write(definition, fields, previous=content.fields)
    content.meta = meta
    content.status = "draft"
    content.published_at = None
    cancel_consumed_manual_schedule(content, "draft")
    content.version += 1
    content.updated_by = current_user.user_id
    await flush_content_change(session)
    await session.refresh(content)

    snapshot_version(session, content, change_type="unpublish", user_id=current_user.user_id)
    after_audit = audit_content_snapshot(content)
    record_audit(
        session,
        current_user,
        "content.unpublish",
        "content",
        content.id,
        payload={**after_audit, "changes": audit_content_changes(before_audit, after_audit)},
        ip=request_ip(http_request),
    )
    await session.flush()

    await emit_content_event(session, background, WebhookEvent.CONTENT_UNPUBLISHED, content)
    return content_to_response(content)
