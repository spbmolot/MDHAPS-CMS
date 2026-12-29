"""Internationalization (i18n) API endpoints"""

import copy
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.api.content import (
    audit_mapping_changes,
    can_see_drafts,
    content_preview_token_allows,
    content_type_definition,
)
from app.api.content_types import with_plugin_types
from app.config import Settings, get_settings
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content
from app.db.models.content_version import ContentVersion
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session
from app.security.auth import (
    TokenData,
    get_current_user_optional,
    require_permission,
)
from app.services.audit import record_audit, request_ip
from app.services.editorial_policy import check_direct_release
from app.services.events import emit_content_event, emit_webhook_events
from app.services.publication import prepare_fields_for_write
from app.services.search_indexer import content_types_in_use
from app.services.sync_jobs import deliver_background, enqueue
from app.services.themes import check_page_release
from app.services.translation_state import (
    retained_numbers,
    shared_names,
    translation_progress,
)

router = APIRouter()

# ============ Locale Schemas ============

class LocaleCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=10, pattern="^[a-z]{2}(-[A-Z]{2})?$")
    name: str = Field(..., min_length=1, max_length=100)
    native_name: str = Field(..., min_length=1, max_length=100)
    is_default: bool = False
    direction: str = Field(default="ltr", pattern="^(ltr|rtl)$")


class LocaleUpdate(BaseModel):
    name: Optional[str] = None
    native_name: Optional[str] = None
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None
    direction: Optional[str] = None


class LocaleResponse(BaseModel):
    id: str
    code: str
    name: str
    native_name: str
    is_default: bool
    is_active: bool
    direction: str


# ============ Translation Schemas ============

class SourceExpectation(BaseModel):
    expected_source_version: int | None = Field(None, ge=1, strict=True)
    expected_content_id: str | None = Field(None, min_length=1, max_length=100)


class TranslationCreate(SourceExpectation):
    locale_code: str
    fields: dict
    meta: Optional[dict] = None
    status: str = Field(default="draft", pattern="^(draft|review|published)$")


class TranslationUpdate(SourceExpectation):
    confirm_numbers: bool = Field(False, strict=True)
    expected_version: int | None = Field(None, ge=1, strict=True)
    expected_id: str | None = Field(None, min_length=1)
    fields: Optional[dict] = None
    meta: Optional[dict] = None
    status: Optional[str] = Field(None, pattern="^(draft|review|published)$")


class TranslationResponse(BaseModel):
    id: str
    version: int
    source_version: int | None = None
    content_id: str
    locale_code: str
    locale_name: str
    fields: dict
    meta: Optional[dict]
    status: str
    progress: int
    translated_by: Optional[str]
    created_at: datetime
    updated_at: datetime


class TranslationListResponse(BaseModel):
    items: list[TranslationResponse]
    total: int
    available_locales: list[LocaleResponse]
    missing_locales: list[LocaleResponse]


# ============ Locale Endpoints ============

@router.get("/locales", response_model=list[LocaleResponse])
async def list_locales(
    active_only: bool = Query(True),
    session: AsyncSession = Depends(get_session),
) -> list[LocaleResponse]:
    """Get all locales"""
    query = select(Locale).order_by(Locale.is_default.desc(), Locale.name)

    if active_only:
        query = query.where(Locale.is_active == True)

    result = await session.execute(query)
    locales = list(result.scalars().all())

    return [
        LocaleResponse(
            id=loc.id,
            code=loc.code,
            name=loc.name,
            native_name=loc.native_name,
            is_default=loc.is_default,
            is_active=loc.is_active,
            direction=loc.direction,
        )
        for loc in locales
    ]


@router.post("/locales", response_model=LocaleResponse, status_code=status.HTTP_201_CREATED)
async def create_locale(
    data: LocaleCreate,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("locales:manage")),
) -> LocaleResponse:
    """Create a new locale"""
    # Check if code exists
    result = await session.execute(
        select(Locale.id).where(Locale.code == data.code)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Locale '{data.code}' already exists",
        )

    # If setting as default, unset other defaults
    if data.is_default:
        await session.execute(
            select(Locale).where(Locale.is_default == True)
        )
        result = await session.execute(select(Locale).where(Locale.is_default == True))
        for loc in result.scalars().all():
            loc.is_default = False

    locale = Locale(
        code=data.code,
        name=data.name,
        native_name=data.native_name,
        is_default=data.is_default,
        is_active=True,
        direction=data.direction,
    )

    session.add(locale)
    await session.flush()
    await session.refresh(locale)

    # A created row is active immediately, so even a non-default create changes
    # the active locale set that search indexing reconciles.
    background.add_task(
        deliver_background,
        enqueue(session, "search", action="locales"),
        enqueue(session, "theme", action="tag", value="content"),
    )

    return LocaleResponse(
        id=locale.id,
        code=locale.code,
        name=locale.name,
        native_name=locale.native_name,
        is_default=locale.is_default,
        is_active=locale.is_active,
        direction=locale.direction,
    )


@router.put("/locales/{code}", response_model=LocaleResponse)
async def update_locale(
    code: str,
    data: LocaleUpdate,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("locales:manage")),
) -> LocaleResponse:
    """Update a locale"""
    result = await session.execute(
        select(Locale).where(Locale.code == code)
    )
    locale = result.scalar_one_or_none()

    if not locale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locale '{code}' not found",
        )

    final_is_active = data.is_active if data.is_active is not None else locale.is_active
    if locale.is_default and locale.is_active and data.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate the active default locale without assigning another active default",
        )
    if data.is_default is True and not final_is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Default locale must be active",
        )

    search_reindex_needed = False
    if data.name is not None:
        locale.name = data.name
    if data.native_name is not None:
        locale.native_name = data.native_name
    if data.direction is not None:
        locale.direction = data.direction
    if data.is_active is not None:
        if data.is_active != locale.is_active:
            search_reindex_needed = True
        locale.is_active = data.is_active

    if data.is_default is True:
        if not locale.is_default:
            search_reindex_needed = True
        # Unset other defaults
        result = await session.execute(select(Locale).where(Locale.is_default == True))
        for loc in result.scalars().all():
            loc.is_default = False
        locale.is_default = True

    await session.flush()
    await session.refresh(locale)

    if search_reindex_needed:
        background.add_task(
            deliver_background,
            enqueue(session, "search", action="locales"),
            enqueue(session, "theme", action="tag", value="content"),
        )

    return LocaleResponse(
        id=locale.id,
        code=locale.code,
        name=locale.name,
        native_name=locale.native_name,
        is_default=locale.is_default,
        is_active=locale.is_active,
        direction=locale.direction,
    )


@router.delete("/locales/{code}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_locale(
    code: str,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("locales:manage")),
) -> None:
    """Delete a locale"""
    result = await session.execute(
        select(Locale).where(Locale.code == code)
    )
    locale = result.scalar_one_or_none()

    if not locale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locale '{code}' not found",
        )

    if locale.is_default:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete default locale",
        )

    # The code disappears from the database with the commit, so capture it and
    # the type set now. The background task runs after that commit and clears
    # exactly these per-type indexes before reconciling the remaining locales.
    locale_code = locale.code
    type_names = await content_types_in_use(session)
    await session.delete(locale)
    await flush_translation_change(session)
    job = enqueue(session, "search", action="delete_locale", locale=locale_code, types=type_names)
    background.add_task(
        deliver_background, job, enqueue(session, "theme", action="tag", value="content")
    )


# ============ Translation Endpoints ============

def source_conflict(version: int | None) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "source_conflict",
            "version": version,
            "message": "The source changed. Review the current original before saving.",
        },
    )


async def translation_source(
    session: AsyncSession, content_type: str, slug: str, expected: SourceExpectation
) -> Content:
    query = select(Content).where(Content.content_type_id == content_type, Content.slug == slug)
    guarded = expected.expected_source_version is not None or expected.expected_content_id is not None
    # Concurrent translators may share this lock. An original update must wait until commit.
    content = await session.scalar(query.with_for_update(read=True) if guarded else query)
    if not content:
        if guarded:
            raise source_conflict(None)
        raise HTTPException(404, f"Content not found: {content_type}/{slug}")
    if (
        expected.expected_content_id not in (None, content.id)
        or expected.expected_source_version not in (None, content.version)
    ):
        raise source_conflict(content.version)
    return content


async def verify_sqlite_source(
    session: AsyncSession, content: Content, expected: SourceExpectation
) -> None:
    # SQLite ignores FOR SHARE. Re-read after flush, while we own its writer lock.
    if session.get_bind().dialect.name != "sqlite" or (
        expected.expected_source_version is None and expected.expected_content_id is None
    ):
        return
    version = await session.scalar(select(Content.version).where(Content.id == content.id))
    if version != content.version:
        raise source_conflict(version)


def translation_conflict() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "version_conflict",
            "message": "This translation has changed. Compare your edits with the latest version.",
        },
    )


def check_translation(
    translation: ContentTranslation | None, locale_code: str, expected_version: int | None, expected_id: str | None,
) -> ContentTranslation:
    """A deleted and recreated translation can have the same version but a different id."""
    if translation is None:
        if expected_version is not None or expected_id is not None:
            raise translation_conflict()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Translation not found for locale '{locale_code}'",
        )
    if expected_version is not None and translation.version != expected_version:
        raise translation_conflict()
    if expected_id is not None and translation.id != expected_id:
        raise translation_conflict()
    return translation


async def flush_translation_change(session: AsyncSession) -> None:
    """Compare the version again atomically on UPDATE or DELETE, before scheduling events."""
    try:
        await session.flush()
    except StaleDataError as exc:
        raise translation_conflict() from exc
    except IntegrityError as exc:
        # Two editors may both have observed a missing translation before POST.
        reason = str(exc.orig)
        if "uq_content_locale" in reason or "content_translations.content_id, content_translations.locale_id" in reason:
            raise translation_conflict() from exc
        raise


def audit_translation_snapshot(
    content_type: str,
    slug: str,
    locale_code: str,
    translation: ContentTranslation,
) -> dict[str, Any]:
    """The auditable state of a translation row; secrets inside it are redacted centrally."""
    return {
        "content_type": content_type,
        "slug": slug,
        "locale_code": locale_code,
        "version": translation.version,
        "status": translation.status,
        "progress": translation.progress,
        "fields": copy.deepcopy(translation.fields or {}),
        "meta": copy.deepcopy(translation.meta),
    }


def audit_translation_changes(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    changes = {}
    for key in ("content_type", "slug", "locale_code", "status", "progress"):
        if before.get(key) != after.get(key):
            changes[key] = {"old": before.get(key), "new": after.get(key)}
    field_changes = audit_mapping_changes(before.get("fields"), after.get("fields"))
    if field_changes:
        changes["fields"] = field_changes
    meta_changes = audit_mapping_changes(before.get("meta"), after.get("meta"))
    if meta_changes:
        changes["meta"] = meta_changes
    return changes


async def emit_translation_changed(
    session: AsyncSession, background: BackgroundTasks, content: Content,
    translation: ContentTranslation, locale: str, event: str, old_status: str | None = None,
    *, notify_parent: bool = True,
) -> None:
    """Keep the parent update for ISR, plugins and existing subscribers."""
    events = [event]
    if event != WebhookEvent.TRANSLATION_DELETED:
        if translation.status == "published" and old_status != "published":
            events.append(WebhookEvent.TRANSLATION_PUBLISHED)
        elif translation.status != "published" and old_status == "published":
            events.append(WebhookEvent.TRANSLATION_UNPUBLISHED)
    await emit_webhook_events(
        session, background, events, "translation", translation.id,
        {"id": translation.id, "content_id": content.id, "content_type_id": content.content_type_id,
         "slug": content.slug, "locale_code": locale, "status": translation.status},
    )
    if not notify_parent:
        return
    await emit_content_event(
        session,
        background,
        WebhookEvent.CONTENT_UPDATED,
        content,
        previous_status=content.status,
    )


@router.get("/content/{content_type}/{slug}/translations", response_model=TranslationListResponse)
async def list_translations(
    content_type: str,
    slug: str,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("translations:read")),
) -> TranslationListResponse:
    """Get all translations for content"""
    # Find content
    result = await session.execute(
        select(Content).where(
            Content.content_type_id == content_type,
            Content.slug == slug,
        )
    )
    content = result.scalar_one_or_none()

    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    # Get all active locales
    result = await session.execute(
        select(Locale).where(Locale.is_active == True).order_by(Locale.is_default.desc(), Locale.name)
    )
    all_locales = list(result.scalars().all())

    # Get translations
    result = await session.execute(
        select(ContentTranslation, Locale)
        .join(Locale, ContentTranslation.locale_id == Locale.id)
        .where(ContentTranslation.content_id == content.id)
    )
    translations_with_locales = list(result.all())

    translated_locale_ids = {t.locale_id for t, _ in translations_with_locales}

    # Recompute legacy percentages without mutating translations on read.
    definition = (await with_plugin_types(session, settings)).get(content_type, {})
    items = [
        TranslationResponse(
            id=t.id,
            version=t.version,
            source_version=t.source_version,
            content_id=t.content_id,
            locale_code=loc.code,
            locale_name=loc.name,
            fields=t.fields,
            meta=t.meta,
            status=t.status,
            progress=translation_progress(
                definition, content.fields, t.fields, published=t.status == "published"
            ),
            translated_by=t.translated_by,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t, loc in translations_with_locales
    ]

    available_locales = [
        LocaleResponse(
            id=loc.id,
            code=loc.code,
            name=loc.name,
            native_name=loc.native_name,
            is_default=loc.is_default,
            is_active=loc.is_active,
            direction=loc.direction,
        )
        for loc in all_locales
    ]

    missing_locales = [
        LocaleResponse(
            id=loc.id,
            code=loc.code,
            name=loc.name,
            native_name=loc.native_name,
            is_default=loc.is_default,
            is_active=loc.is_active,
            direction=loc.direction,
        )
        for loc in all_locales
        if loc.id not in translated_locale_ids
    ]

    return TranslationListResponse(
        items=items,
        total=len(items),
        available_locales=available_locales,
        missing_locales=missing_locales,
    )


@router.get("/content/{content_type}/{slug}/translations/{locale_code}", response_model=TranslationResponse)
async def get_translation(
    content_type: str,
    slug: str,
    locale_code: str,
    draft_token: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData | None = Depends(get_current_user_optional),
) -> TranslationResponse:
    """Get translation for specific locale.

    Public endpoint: anonymous requests see a translation only when both the
    translation and the content itself are published. Drafts answer 404, the
    same as missing content, so their existence is not leaked either.
    Translations of a deactivated locale answer 404 the same way: a locale
    switched off must disappear from the public site entirely. Contributors
    and above (the admin sends its token) see every status and every locale.
    A valid content preview token for exactly this content type and slug grants
    the same visibility, but only within this translation endpoint.
    """
    drafts_visible = can_see_drafts(current_user)
    # Find content
    result = await session.execute(
        select(Content).where(
            Content.content_type_id == content_type,
            Content.slug == slug,
        )
    )
    content = result.scalar_one_or_none()
    drafts_visible = drafts_visible or bool(
        content and draft_token and content_preview_token_allows(draft_token, content, settings)
    )

    if not content or (not drafts_visible and content.status != "published"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    # Find locale
    result = await session.execute(
        select(Locale).where(Locale.code == locale_code)
    )
    locale = result.scalar_one_or_none()

    if not locale or (not drafts_visible and not locale.is_active):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locale '{locale_code}' not found",
        )

    # Find translation
    result = await session.execute(
        select(ContentTranslation).where(
            ContentTranslation.content_id == content.id,
            ContentTranslation.locale_id == locale.id,
        )
    )
    translation = result.scalar_one_or_none()

    from app.api.content import preview_revision
    revision = await preview_revision(session, draft_token, content, settings)
    if revision:
        part = revision.data["translations"].get(locale_code)
        if part and part["locale_id"] == locale.id:
            definition = (await with_plugin_types(session, settings)).get(content_type, {})
            return TranslationResponse(
                id=revision.id, version=revision.number, content_id=content.id,
                locale_code=locale.code, locale_name=locale.name, fields=part["fields"],
                meta=part["meta"], status="published", translated_by=part["author"],
                progress=translation_progress(definition, revision.data["fields"], part["fields"]),
                created_at=revision.created_at, updated_at=revision.created_at,
            )
        drafts_visible = False
    if not translation or (not drafts_visible and translation.status != "published"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Translation not found for locale '{locale_code}'",
        )

    definition = (await with_plugin_types(session, settings)).get(content_type, {})
    return TranslationResponse(
        id=translation.id,
        version=translation.version,
        source_version=translation.source_version,
        content_id=translation.content_id,
        locale_code=locale.code,
        locale_name=locale.name,
        fields=translation.fields,
        meta=translation.meta,
        status=translation.status,
        progress=translation_progress(
            definition, content.fields, translation.fields, published=translation.status == "published"
        ),
        translated_by=translation.translated_by,
        created_at=translation.created_at,
        updated_at=translation.updated_at,
    )


@router.post("/content/{content_type}/{slug}/translations", response_model=TranslationResponse, status_code=status.HTTP_201_CREATED)
async def create_translation(
    content_type: str,
    slug: str,
    data: TranslationCreate,
    background: BackgroundTasks,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("translations:write")),
) -> TranslationResponse:
    """Create translation for content"""
    if data.status == "published" and not current_user.can("translations:publish"):
        raise HTTPException(403, "translations:publish required")
    content = await translation_source(session, content_type, slug, data)

    # Find locale
    result = await session.execute(
        select(Locale).where(Locale.code == data.locale_code)
    )
    locale = result.scalar_one_or_none()

    if not locale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locale '{data.locale_code}' not found",
        )

    # Check if translation exists
    result = await session.execute(
        select(ContentTranslation.id).where(
            ContentTranslation.content_id == content.id,
            ContentTranslation.locale_id == locale.id,
        )
    )
    if result.scalar_one_or_none():
        raise translation_conflict()

    definition = await content_type_definition(session, settings, content_type)
    fields = prepare_fields_for_write(definition, data.fields, source=content.fields)
    if data.status == "published":
        await check_direct_release(session)
        await check_page_release(session, content_type, fields, slug=content.slug)
    # Calculate progress
    progress = translation_progress(
        definition, content.fields, fields, published=data.status == "published"
    )

    translation = ContentTranslation(
        content_id=content.id,
        source_version=content.version,
        locale_id=locale.id,
        fields=fields,
        meta=data.meta,
        status=data.status,
        progress=progress,
        translated_by=current_user.user_id,
    )

    session.add(translation)
    await flush_translation_change(session)
    await verify_sqlite_source(session, content, data)
    await session.refresh(translation)

    record_audit(
        session,
        current_user,
        "translation.create",
        "translation",
        translation.id,
        payload=audit_translation_snapshot(content_type, slug, locale.code, translation),
        ip=request_ip(http_request),
    )
    await session.flush()

    await emit_translation_changed(
        session, background, content, translation, locale.code, WebhookEvent.TRANSLATION_CREATED
    )

    return TranslationResponse(
        id=translation.id,
        version=translation.version,
        source_version=translation.source_version,
        content_id=translation.content_id,
        locale_code=locale.code,
        locale_name=locale.name,
        fields=translation.fields,
        meta=translation.meta,
        status=translation.status,
        progress=translation.progress,
        translated_by=translation.translated_by,
        created_at=translation.created_at,
        updated_at=translation.updated_at,
    )


@router.put("/content/{content_type}/{slug}/translations/{locale_code}", response_model=TranslationResponse)
async def update_translation(
    content_type: str,
    slug: str,
    locale_code: str,
    data: TranslationUpdate,
    background: BackgroundTasks,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    current_user: TokenData = Depends(require_permission("translations:write")),
) -> TranslationResponse:
    """Update translation"""
    content = await translation_source(session, content_type, slug, data)

    # Find locale
    result = await session.execute(
        select(Locale).where(Locale.code == locale_code)
    )
    locale = result.scalar_one_or_none()

    if not locale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locale '{locale_code}' not found",
        )

    # Find translation
    result = await session.execute(
        select(ContentTranslation).where(
            ContentTranslation.content_id == content.id,
            ContentTranslation.locale_id == locale.id,
        )
    )
    translation = check_translation(
        result.scalar_one_or_none(), locale_code, data.expected_version, data.expected_id
    )
    before_audit = audit_translation_snapshot(content_type, slug, locale.code, translation)
    if "published" in (translation.status, data.status) and not current_user.can("translations:publish"):
        raise HTTPException(403, "translations:publish required")
    definition = await content_type_definition(session, settings, content_type)
    if data.fields is not None or data.status in ("review", "published"):
        fields = data.fields if data.fields is not None else translation.fields
        translation.fields = prepare_fields_for_write(
            definition, fields, source=content.fields, previous=translation.fields
        )
        if translation.source_version and translation.source_version != content.version and not (
            data.confirm_numbers and data.expected_source_version == content.version
        ):
            baseline = await session.scalar(select(ContentVersion.fields).where(
                ContentVersion.content_id == content.id,
                ContentVersion.version == translation.source_version,
            ))
            if baseline is not None:
                paths = retained_numbers(
                    baseline, content.fields, translation.fields, shared_names(definition["fields"])
                )
                if paths:
                    raise HTTPException(422, detail={
                        "code": "review_numbers", "fields": paths[:20],
                        "message": "Review numbers from the previous source before saving.",
                    })
        if data.fields is not None:
            translation.source_version = content.version

    if data.meta is not None:
        translation.meta = data.meta

    if data.status is not None:
        translation.status = data.status
    if translation.status == "published":
        await check_direct_release(session)
        await check_page_release(session, content_type, translation.fields, slug=content.slug)

    translation.progress = translation_progress(
        definition, content.fields, translation.fields, published=translation.status == "published"
    )

    translation.version += 1
    await flush_translation_change(session)
    await verify_sqlite_source(session, content, data)
    await session.refresh(translation)

    after_audit = audit_translation_snapshot(content_type, slug, locale.code, translation)
    record_audit(
        session,
        current_user,
        "translation.update",
        "translation",
        translation.id,
        payload={**after_audit, "changes": audit_translation_changes(before_audit, after_audit)},
        ip=request_ip(http_request),
    )
    await session.flush()

    await emit_translation_changed(
        session, background, content, translation, locale.code,
        WebhookEvent.TRANSLATION_UPDATED, before_audit["status"],
    )

    return TranslationResponse(
        id=translation.id,
        version=translation.version,
        source_version=translation.source_version,
        content_id=translation.content_id,
        locale_code=locale.code,
        locale_name=locale.name,
        fields=translation.fields,
        meta=translation.meta,
        status=translation.status,
        progress=translation.progress,
        translated_by=translation.translated_by,
        created_at=translation.created_at,
        updated_at=translation.updated_at,
    )


@router.delete("/content/{content_type}/{slug}/translations/{locale_code}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_translation(
    content_type: str,
    slug: str,
    locale_code: str,
    background: BackgroundTasks,
    http_request: Request,
    expected_version: int | None = Query(None, ge=1),
    expected_id: str | None = Query(None, min_length=1),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("translations:delete")),
) -> None:
    """Delete translation"""
    # Find content
    result = await session.execute(
        select(Content).where(
            Content.content_type_id == content_type,
            Content.slug == slug,
        )
    )
    content = result.scalar_one_or_none()

    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content not found: {content_type}/{slug}",
        )

    # Find locale
    result = await session.execute(
        select(Locale).where(Locale.code == locale_code)
    )
    locale = result.scalar_one_or_none()

    if not locale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locale '{locale_code}' not found",
        )

    # Find and delete translation
    result = await session.execute(
        select(ContentTranslation).where(
            ContentTranslation.content_id == content.id,
            ContentTranslation.locale_id == locale.id,
        )
    )
    translation = check_translation(result.scalar_one_or_none(), locale_code, expected_version, expected_id)
    if translation.status == "published" and not current_user.can("translations:publish"):
        raise HTTPException(403, "translations:publish required")

    record_audit(
        session,
        current_user,
        "translation.delete",
        "translation",
        translation.id,
        payload=audit_translation_snapshot(content_type, slug, locale.code, translation),
        ip=request_ip(http_request),
    )
    await session.delete(translation)
    await flush_translation_change(session)
    await emit_translation_changed(
        session, background, content, translation, locale.code, WebhookEvent.TRANSLATION_DELETED
    )


# ============ Translation Stats ============

@router.get("/stats/translations")
async def get_translation_stats(
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("translations:read")),
) -> dict:
    """Get translation statistics"""
    # Total content
    result = await session.execute(select(func.count(Content.id)))
    total_content = result.scalar() or 0

    # Total locales
    result = await session.execute(
        select(func.count(Locale.id)).where(Locale.is_active == True)
    )
    total_locales = result.scalar() or 0

    # Total translations
    result = await session.execute(select(func.count(ContentTranslation.id)))
    total_translations = result.scalar() or 0

    # Translations by status
    result = await session.execute(
        select(ContentTranslation.status, func.count(ContentTranslation.id))
        .group_by(ContentTranslation.status)
    )
    by_status = {row[0]: row[1] for row in result.all()}

    # Average progress
    result = await session.execute(
        select(func.avg(ContentTranslation.progress))
    )
    avg_progress = round(result.scalar() or 0, 1)

    # Coverage (translations / (content * locales))
    max_translations = total_content * total_locales
    coverage = round((total_translations / max_translations) * 100, 1) if max_translations > 0 else 0

    return {
        "total_content": total_content,
        "total_locales": total_locales,
        "total_translations": total_translations,
        "by_status": by_status,
        "average_progress": avg_progress,
        "coverage_percent": coverage,
    }
