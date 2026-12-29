"""Content versions API endpoints"""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.content import (
    audit_content_changes,
    audit_content_snapshot,
    check_version,
    content_type_definition,
    flush_content_change,
    snapshot_version,
)
from app.config import Settings, get_settings
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content
from app.db.models.content_version import ContentVersion
from app.db.session import get_session
from app.security.auth import TokenData, require_permission
from app.services.audit import record_audit, request_ip
from app.services.editorial_policy import check_direct_release
from app.services.events import emit_content_event
from app.services.publication import prepare_fields_for_write
from app.services.themes import check_page_release
from app.services.translation_state import version_differences

router = APIRouter()


class VersionResponse(BaseModel):
    """Schema for version response"""
    id: str
    content_id: str
    version: int
    content_type_id: str
    slug: str
    status: str
    fields: dict
    meta: dict | None
    change_type: str
    change_summary: str | None
    created_by: str | None
    created_at: datetime


class VersionListResponse(BaseModel):
    """Schema for paginated version list"""
    items: list[VersionResponse]
    total: int
    page: int
    limit: int


class VersionCompareResponse(BaseModel):
    """Schema for version comparison"""
    version_a: VersionResponse
    version_b: VersionResponse
    changes: dict
    differences: list[dict[str, Any]]


def version_to_response(version: ContentVersion) -> VersionResponse:
    """Convert ContentVersion model to response"""
    return VersionResponse(
        id=version.id,
        content_id=version.content_id,
        version=version.version,
        content_type_id=version.content_type_id,
        slug=version.slug,
        status=version.status,
        fields=version.fields,
        meta=version.meta,
        change_type=version.change_type,
        change_summary=version.change_summary,
        created_by=version.created_by,
        created_at=version.created_at,
    )


@router.get("/{content_type}/{slug}/versions", response_model=VersionListResponse)
async def list_versions(
    content_type: str,
    slug: str,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("versions:read")),
) -> VersionListResponse:
    """Get version history for content"""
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

    skip = (page - 1) * limit

    # Get versions
    query = (
        select(ContentVersion)
        .where(ContentVersion.content_id == content.id)
        .order_by(ContentVersion.version.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await session.execute(query)
    versions = list(result.scalars().all())

    # Get total count
    count_result = await session.execute(
        select(func.count(ContentVersion.id))
        .where(ContentVersion.content_id == content.id)
    )
    total = count_result.scalar() or 0

    return VersionListResponse(
        items=[version_to_response(v) for v in versions],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/{content_type}/{slug}/versions/compare", response_model=VersionCompareResponse)
async def compare_versions(
    content_type: str,
    slug: str,
    version_a: int = Query(..., description="First version number"),
    version_b: int = Query(..., description="Second version number"),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("versions:read")),
) -> VersionCompareResponse:
    """Compare two versions of content"""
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

    # Get both versions
    result = await session.execute(
        select(ContentVersion).where(
            ContentVersion.content_id == content.id,
            ContentVersion.version.in_([version_a, version_b]),
        )
    )
    versions = {v.version: v for v in result.scalars().all()}

    if version_a not in versions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version_a} not found",
        )

    if version_b not in versions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version_b} not found",
        )

    va = versions[version_a]
    vb = versions[version_b]

    # Keep the existing top-level contract for clients that consume changes.fields.
    differences = list(version_differences(
        {"fields": va.fields, "meta": va.meta, "slug": va.slug, "status": va.status},
        {"fields": vb.fields, "meta": vb.meta, "slug": vb.slug, "status": vb.status},
        [],
    ))
    changes = {
        "slug": {"old": va.slug, "new": vb.slug} if va.slug != vb.slug else None,
        "status": {"old": va.status, "new": vb.status} if va.status != vb.status else None,
        "fields": {},
    }

    # Compare fields
    for change in differences:
        if change["path"][0] == "fields":
            key = change["path"][1]
            changes["fields"][key] = {"old": va.fields.get(key), "new": vb.fields.get(key)}

    # Remove None values
    changes = {k: v for k, v in changes.items() if v}

    return VersionCompareResponse(
        version_a=version_to_response(va),
        version_b=version_to_response(vb),
        changes=changes,
        differences=differences,
    )




@router.get("/{content_type}/{slug}/versions/{version_num}", response_model=VersionResponse)
async def get_version(
    content_type: str,
    slug: str,
    version_num: int,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("versions:read")),
) -> VersionResponse:
    """Get specific version of content"""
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

    # Get version
    result = await session.execute(
        select(ContentVersion).where(
            ContentVersion.content_id == content.id,
            ContentVersion.version == version_num,
        )
    )
    version = result.scalar_one_or_none()

    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version_num} not found",
        )

    return version_to_response(version)


@router.post("/{content_type}/{slug}/versions/{version_num}/restore")
async def restore_version(
    content_type: str,
    slug: str,
    version_num: int,
    background: BackgroundTasks,
    http_request: Request,
    expected_version: int | None = Query(None, ge=1),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content:publish")),
) -> dict:
    """Restore content to a specific version"""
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

    check_version(content, expected_version)
    # Get version to restore
    result = await session.execute(
        select(ContentVersion).where(
            ContentVersion.content_id == content.id,
            ContentVersion.version == version_num,
        )
    )
    version = result.scalar_one_or_none()

    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version_num} not found",
        )

    # The current state is already snapshotted by the mutation that produced it
    # (create/update/publish/unpublish all write ContentVersion records), so no
    # "before restore" snapshot is needed here.

    # Restore content from version. Slugs are unique per type, so restoring an
    # older slug must fail as a client conflict rather than as a database 500.
    if version.slug != content.slug:
        result = await session.execute(
            select(Content.id).where(
                Content.content_type_id == content.content_type_id,
                Content.slug == version.slug,
                Content.id != content.id,
            )
        )
        if result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Slug '{version.slug}' already exists",
            )

    # A snapshot can predate newly required fields or a narrower set of block
    # types and choices. Validate a copy before changing the live entry.
    definition = await content_type_definition(session, settings, content_type)
    restored_fields = prepare_fields_for_write(definition, version.fields, previous=content.fields)
    if content.status == "published" or content.publish_at:
        await check_direct_release(session)
        await check_page_release(session, content_type, restored_fields, content.id, slug=version.slug)
    previous_slug = content.slug
    before_audit = audit_content_snapshot(content)
    content.slug = version.slug
    content.fields = restored_fields
    content.meta = version.meta
    content.version += 1
    content.updated_by = current_user.user_id
    await flush_content_change(session)

    snapshot_version(
        session,
        content,
        change_type="restore",
        summary=f"Restored from version {version_num}",
        user_id=current_user.user_id,
    )
    after_audit = audit_content_snapshot(content)
    record_audit(
        session,
        current_user,
        "content.restore",
        "content",
        content.id,
        payload={
            **after_audit,
            "restored_from_version": version_num,
            "changes": audit_content_changes(before_audit, after_audit),
        },
        ip=request_ip(http_request),
    )

    await session.flush()
    await session.refresh(content)

    await emit_content_event(
        session,
        background,
        WebhookEvent.CONTENT_UPDATED,
        content,
        previous_status=before_audit["status"],
        previous_slug=previous_slug,
    )

    return {
        "message": f"Content restored to version {version_num}",
        "new_version": content.version,
    }
