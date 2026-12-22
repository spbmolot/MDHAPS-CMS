"""API key management endpoints"""

import hashlib
import secrets
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.db.core_models import Role, User
from app.db.models.api_key import APIKey
from app.db.session import get_session
from app.security.auth import TokenData, require_permission
from app.security.permissions import ALLOWED_SCOPES, issuer_allows, key_permissions
from app.services.audit import record_audit, request_ip

router = APIRouter()


def check_scope_grants(user: TokenData, scopes: list[str]) -> None:
    if not key_permissions(scopes) <= user.permissions:
        raise HTTPException(status_code=403, detail="Cannot grant permissions you do not have")


def validate_name_value(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    if not 1 <= len(value) <= 200:
        raise ValueError("name must be 1-200 characters after trimming")
    return value


def validate_scopes_value(value: Optional[list[str]]) -> Optional[list[str]]:
    if value is None:
        return None
    if not value:
        raise ValueError("scopes must not be empty")
    if len(set(value)) != len(value):
        raise ValueError("scopes must not contain duplicates")
    unknown = sorted(set(value) - ALLOWED_SCOPES)
    if unknown:
        raise ValueError(f"unknown scopes: {', '.join(unknown)}")
    return value


def validate_expires_at_value(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    if value <= datetime.now(timezone.utc):
        raise ValueError("expires_at must be in the future")
    return value


class APIKeyCreate(BaseModel):
    """Schema for creating an API key"""
    name: str
    scopes: list[str]
    expires_at: Optional[datetime] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return validate_name_value(value) or ""

    @field_validator("scopes")
    @classmethod
    def validate_scopes(cls, value: list[str]) -> list[str]:
        return validate_scopes_value(value) or []

    @field_validator("expires_at")
    @classmethod
    def validate_expires_at(cls, value: Optional[datetime]) -> Optional[datetime]:
        return validate_expires_at_value(value)


class APIKeyUpdate(BaseModel):
    """Schema for updating API key metadata and scopes"""
    name: Optional[str] = None
    scopes: Optional[list[str]] = None
    expires_at: Optional[datetime] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        return validate_name_value(value)

    @field_validator("scopes")
    @classmethod
    def validate_scopes(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        return validate_scopes_value(value)

    @field_validator("expires_at")
    @classmethod
    def validate_expires_at(cls, value: Optional[datetime]) -> Optional[datetime]:
        # PATCH validity depends on the stored row: resending the unchanged
        # expiration of an already expired key is a no-op, while any new past
        # expiration is rejected in update_api_key.
        return normalize_datetime_to_utc(value)


class APIKeyResponse(BaseModel):
    """Public API key metadata; never includes the secret or its hash"""
    id: str
    name: str
    prefix: str
    scopes: list[str]
    created_by: str
    created_at: datetime
    expires_at: Optional[datetime]
    last_used_at: Optional[datetime]
    revoked_at: Optional[datetime]


class APIKeyCreateResponse(APIKeyResponse):
    """The only response that includes the full secret"""
    key: str


class APIKeyListResponse(BaseModel):
    items: list[APIKeyResponse]
    grantable_scopes: list[str]


def api_key_to_response(api_key: APIKey) -> APIKeyResponse:
    return APIKeyResponse(
        id=api_key.id,
        name=api_key.name,
        prefix=api_key.prefix,
        scopes=api_key.scopes or [],
        created_by=api_key.created_by,
        created_at=api_key.created_at,
        expires_at=api_key.expires_at,
        last_used_at=api_key.last_used_at,
        revoked_at=api_key.revoked_at,
    )


def generate_api_key() -> tuple[str, str, str]:
    """Return (full key, display prefix, stored hash)."""
    random_part = secrets.token_urlsafe(32)
    full_key = f"mk_live_{random_part}"
    return full_key, random_part[:8], hashlib.sha256(full_key.encode()).hexdigest()


def api_key_audit_snapshot(api_key: APIKey) -> dict:
    """Metadata safe to audit; neither the raw key nor key_hash is included."""
    return {
        "name": api_key.name,
        "prefix": api_key.prefix,
        "scopes": api_key.scopes or [],
        "created_by": api_key.created_by,
        "expires_at": api_key.expires_at,
        "revoked_at": api_key.revoked_at,
    }


def api_key_audit_changes(before: dict, after: dict) -> dict:
    return {
        key: {"old": before.get(key), "new": after.get(key)}
        for key in sorted(set(before) | set(after))
        if before.get(key) != after.get(key)
    }


async def get_api_key_or_404(session: AsyncSession, key_id: str) -> APIKey:
    api_key = await session.get(APIKey, key_id)
    if api_key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
    return api_key


@router.post("", response_model=APIKeyCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    data: APIKeyCreate,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("api_keys:manage")),
) -> APIKeyCreateResponse:
    """Create an API key. The full key is returned only in this response."""
    check_scope_grants(current_user, data.scopes)
    full_key, prefix, key_hash = generate_api_key()
    api_key = APIKey(
        name=data.name,
        prefix=prefix,
        key_hash=key_hash,
        scopes=data.scopes,
        created_by=current_user.user_id,
        expires_at=data.expires_at,
    )
    session.add(api_key)
    await session.flush()
    await session.refresh(api_key)
    record_audit(
        session,
        current_user,
        "apikey.create",
        "api_key",
        api_key.id,
        payload=api_key_audit_snapshot(api_key),
        ip=request_ip(http_request),
    )

    return APIKeyCreateResponse(
        **api_key_to_response(api_key).model_dump(),
        key=full_key,
    )


@router.get("", response_model=APIKeyListResponse)
async def list_api_keys(
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("api_keys:manage")),
) -> APIKeyListResponse:
    """List API keys, newest first, without secrets or hashes."""
    result = await session.execute(select(APIKey).order_by(APIKey.created_at.desc()))
    return APIKeyListResponse(
        items=[api_key_to_response(api_key) for api_key in result.scalars().all()],
        grantable_scopes=sorted(
            scope for scope in ALLOWED_SCOPES if key_permissions([scope]) <= current_user.permissions
        ),
    )


@router.patch("/{key_id}", response_model=APIKeyResponse)
async def update_api_key(
    key_id: str,
    data: APIKeyUpdate,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("api_keys:manage")),
) -> APIKeyResponse:
    """Rename a key or replace its scopes/expiration."""
    api_key = await get_api_key_or_404(session, key_id)
    check_scope_grants(current_user, api_key.scopes)
    if data.scopes is not None:
        check_scope_grants(current_user, data.scopes)
        if current_user.user_id != api_key.created_by:
            row = (await session.execute(
                select(Role.name, Role.permissions)
                .join(User, User.role_id == Role.id)
                .where(User.id == api_key.created_by, User.is_active.is_(True))
                .with_for_update()
            )).one_or_none()
            if row is None or not issuer_allows(row.name, row.permissions, key_permissions(data.scopes)):
                raise HTTPException(
                    status_code=403, detail="Scopes exceed the API key creator's permissions"
                )
    before_audit = api_key_audit_snapshot(api_key)

    if data.name is not None:
        api_key.name = data.name
    if data.scopes is not None:
        api_key.scopes = data.scopes
    if "expires_at" in data.model_fields_set:
        if data.expires_at is None:
            api_key.expires_at = None
        else:
            new_expires_at = normalize_datetime_to_utc(data.expires_at)
            current_expires_at = normalize_datetime_to_utc(api_key.expires_at)
            unchanged = new_expires_at == current_expires_at
            if not unchanged and new_expires_at <= utc_now():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="expires_at must be in the future",
                )
            if not unchanged:
                api_key.expires_at = new_expires_at

    await session.flush()
    await session.refresh(api_key)
    after_audit = api_key_audit_snapshot(api_key)
    record_audit(
        session,
        current_user,
        "apikey.patch",
        "api_key",
        api_key.id,
        payload={**after_audit, "changes": api_key_audit_changes(before_audit, after_audit)},
        ip=request_ip(http_request),
    )
    return api_key_to_response(api_key)


@router.delete("/{key_id}")
async def revoke_api_key(
    key_id: str,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("api_keys:manage")),
) -> dict[str, str]:
    """Revoke a key without deleting its audit row. Safe to call twice."""
    api_key = await get_api_key_or_404(session, key_id)
    check_scope_grants(current_user, api_key.scopes)
    if api_key.revoked_at is None:
        api_key.revoked_at = datetime.now(timezone.utc)
        await session.flush()
    record_audit(
        session,
        current_user,
        "apikey.revoke",
        "api_key",
        api_key.id,
        payload=api_key_audit_snapshot(api_key),
        ip=request_ip(http_request),
    )
    return {"message": "API key revoked"}
