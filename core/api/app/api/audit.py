"""Audit log read API (admin only)."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.audit import AuditLog
from app.db.session import get_session
from app.security.auth import TokenData, require_permission

router = APIRouter()


class AuditLogItem(BaseModel):
    """One audit row; payloads are redacted before they are stored."""

    id: str
    user_id: str | None
    api_key_id: str | None
    actor_label: str | None
    action: str
    entity_type: str
    entity_id: str | None
    payload: dict | None
    ip: str | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItem]
    total: int
    page: int
    limit: int
    pages: int


def audit_to_response(entry: AuditLog) -> AuditLogItem:
    return AuditLogItem(
        id=entry.id,
        user_id=entry.user_id,
        api_key_id=entry.api_key_id,
        actor_label=entry.actor_label,
        action=entry.action,
        entity_type=entry.entity_type,
        entity_id=entry.entity_id,
        payload=entry.payload,
        ip=entry.ip,
        created_at=entry.created_at,
    )


@router.get("", response_model=AuditLogListResponse)
async def list_audit_log(
    user_id: str | None = Query(None),
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    entity_id: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("audit:read")),
) -> AuditLogListResponse:
    """List audited mutations, newest first. Reads themselves are never audited."""
    conditions = []
    if user_id is not None:
        conditions.append(AuditLog.user_id == user_id)
    if action is not None:
        conditions.append(AuditLog.action == action)
    if entity_type is not None:
        conditions.append(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        conditions.append(AuditLog.entity_id == entity_id)

    query = select(AuditLog)
    count_query = select(func.count()).select_from(AuditLog)
    for condition in conditions:
        query = query.where(condition)
        count_query = count_query.where(condition)

    total = await session.scalar(count_query) or 0
    result = await session.execute(
        query.order_by(AuditLog.created_at.desc()).offset((page - 1) * limit).limit(limit)
    )

    return AuditLogListResponse(
        items=[audit_to_response(entry) for entry in result.scalars().all()],
        total=total,
        page=page,
        limit=limit,
        pages=(total + limit - 1) // limit if total else 0,
    )
