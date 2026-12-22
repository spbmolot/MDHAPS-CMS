"""Admin API endpoints"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings, get_settings
from app.db.core_models import Content, Media, Role, User
from app.db.session import get_session
from app.security.auth import TokenData, hash_password, require_permission
from app.security.permissions import (
    FLEET_CLIENT,
    IMPLIED_PERMISSIONS,
    PERMISSIONS,
    SYSTEM_ROLES,
    expand_permissions,
    role_permissions,
)
from app.schemas.site_profile import SiteSettings
from app.services.events import emit_webhook_events
from app.services.audit import record_audit, request_ip

router = APIRouter()


SUPER_ADMIN = "super_admin"


class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=8)
    first_name: str | None = None
    last_name: str | None = None
    role_id: str = Field(..., min_length=1)
    is_active: bool = True


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    role_id: str | None = None
    is_active: bool | None = None


class RoleCreate(BaseModel):
    model_config = {"extra": "forbid"}
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    model_config = {"extra": "forbid"}
    description: str | None = None
    permissions: list[str] | None = None


def _site_settings_file(settings: Settings) -> Path:
    return settings.config_dir / "site-settings.json"


def load_site_settings(settings: Settings) -> SiteSettings:
    path = _site_settings_file(settings)
    if not path.exists():
        return SiteSettings()
    return SiteSettings(**json.loads(path.read_text(encoding="utf-8")))


def save_site_settings(settings: Settings, data: SiteSettings) -> None:
    """Write atomically: a crash mid-write must not leave a truncated file"""
    path = _site_settings_file(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".site-settings-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data.model_dump(), f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _forbid(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def can_grant(current_user: TokenData, role: Role) -> bool:
    if role.name == FLEET_CLIENT and current_user.role not in {"admin", SUPER_ADMIN}:
        return False
    if role.name == SUPER_ADMIN and current_user.role != SUPER_ADMIN:
        return False
    return role_permissions(role.name, role.permissions) <= current_user.permissions


def ensure_can_grant(current_user: TokenData, role: Role) -> None:
    if not can_grant(current_user, role):
        raise _forbid("Cannot manage a role with higher privileges")


def ensure_can_manage(current_user: TokenData, target: User) -> None:
    if not target.role or not can_grant(current_user, target.role):
        raise _forbid("Cannot manage a user with higher privileges")


async def ensure_other_super_admin_left(session: AsyncSession, target: User) -> None:
    """Refuse changes that would leave no active super_admin"""
    if not (target.role and target.role.name == SUPER_ADMIN and target.is_active):
        return
    others = await session.scalar(
        select(func.count())
        .select_from(User)
        .join(Role, User.role_id == Role.id)
        .where(Role.name == SUPER_ADMIN, User.is_active == True, User.id != target.id)
    )
    if not others:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This is the last active super_admin",
        )


def _user_event(user: User) -> dict[str, Any]:
    return {"id": user.id, "role_id": user.role_id, "is_active": user.is_active}


def user_audit_snapshot(user: User) -> dict[str, Any]:
    return {
        "email": user.email,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role_id": user.role_id,
        "is_active": user.is_active,
    }


def user_audit_changes(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    return {
        key: {"old": before.get(key), "new": after.get(key)}
        for key in sorted(set(before) | set(after))
        if before.get(key) != after.get(key)
    }


async def _get_user(session: AsyncSession, user_id: str) -> User:
    user = await session.scalar(
        select(User).options(selectinload(User.role)).where(User.id == user_id)
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/stats")
async def get_dashboard_stats(
    current_user: TokenData = Depends(require_permission("dashboard:read")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Get dashboard statistics"""
    content_total = await session.scalar(select(func.count()).select_from(Content))
    content_published = await session.scalar(
        select(func.count()).select_from(Content).where(Content.status == "published")
    )
    media_total = await session.scalar(select(func.count()).select_from(Media))
    users_total = await session.scalar(select(func.count()).select_from(User))
    users_active = await session.scalar(
        select(func.count()).select_from(User).where(User.is_active == True)
    )

    return {
        "content": {
            "total": content_total or 0,
            "published": content_published or 0,
            "drafts": (content_total or 0) - (content_published or 0),
        },
        "media": {
            "total": media_total or 0,
        },
        "users": {
            "total": users_total or 0,
            "active": users_active or 0,
        },
    }


@router.get("/users")
async def get_admin_users(
    current_user: TokenData = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_session),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    """Get list of users (users:manage)"""
    skip = (page - 1) * limit
    result = await session.execute(
        select(User)
        .options(selectinload(User.role))
        .offset(skip)
        .limit(limit)
        .order_by(User.created_at.desc())
    )
    users = result.scalars().all()

    total = await session.scalar(select(func.count()).select_from(User))

    return {
        "items": [
            {
                "id": str(u.id),
                "email": u.email,
                "username": u.username,
                "name": f"{u.first_name or ''} {u.last_name or ''}".strip() or u.username,
                "role": u.role.name if u.role else "unknown",
                "role_id": str(u.role_id),
                "is_active": u.is_active,
                "last_login": u.last_login.isoformat() if u.last_login else None,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ],
        "page": page,
        "limit": limit,
        "total": total or 0,
        "pages": ((total or 0) + limit - 1) // limit,
    }


@router.post("/users")
async def create_user(
    data: UserCreate,
    http_request: Request,
    background: BackgroundTasks,
    current_user: TokenData = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Create new user (users:manage)"""
    # Check if email exists
    existing = await session.scalar(select(User).where(User.email == data.email))
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")

    # Check if username exists
    existing = await session.scalar(select(User).where(User.username == data.username))
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    # Check role exists
    role = await session.scalar(select(Role).where(Role.id == data.role_id).with_for_update())
    if not role:
        raise HTTPException(status_code=400, detail="Role not found")
    ensure_can_grant(current_user, role)

    password_hash = hash_password(data.password)

    user = User(
        email=data.email,
        username=data.username,
        password_hash=password_hash,
        first_name=data.first_name,
        last_name=data.last_name,
        role_id=data.role_id,
        is_active=data.is_active,
    )
    session.add(user)
    await session.flush()
    record_audit(
        session,
        current_user,
        "user.create",
        "user",
        user.id,
        payload=user_audit_snapshot(user),
        ip=request_ip(http_request),
    )
    await emit_webhook_events(session, background, ["user.created"], "user", user.id, _user_event(user))
    await session.commit()
    await session.refresh(user)

    return {
        "id": str(user.id),
        "email": user.email,
        "username": user.username,
        "name": f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
        "role": role.name,
        "is_active": user.is_active,
    }


@router.patch("/users/{user_id}")
async def update_user(
    user_id: str,
    data: UserUpdate,
    http_request: Request,
    background: BackgroundTasks,
    current_user: TokenData = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Update user (users:manage)"""
    user = await _get_user(session, user_id)
    ensure_can_manage(current_user, user)
    before_audit = user_audit_snapshot(user)

    demoting = data.role_id is not None and data.role_id != user.role_id
    deactivating = data.is_active is False and user.is_active
    if user.id == current_user.user_id and (demoting or deactivating):
        raise _forbid("You cannot change your own role or deactivate yourself")
    if demoting or deactivating:
        await ensure_other_super_admin_left(session, user)

    if data.email is not None:
        user.email = data.email
    if data.username is not None:
        user.username = data.username
    if data.first_name is not None:
        user.first_name = data.first_name
    if data.last_name is not None:
        user.last_name = data.last_name
    if data.role_id is not None:
        role = await session.scalar(select(Role).where(Role.id == data.role_id).with_for_update())
        if not role:
            raise HTTPException(status_code=400, detail="Role not found")
        ensure_can_grant(current_user, role)
        user.role_id = data.role_id
    if data.is_active is not None:
        user.is_active = data.is_active

    after_audit = user_audit_snapshot(user)
    record_audit(
        session,
        current_user,
        "user.update",
        "user",
        user.id,
        payload={**after_audit, "changes": user_audit_changes(before_audit, after_audit)},
        ip=request_ip(http_request),
    )
    await emit_webhook_events(session, background, ["user.updated"], "user", user.id, _user_event(user))
    await session.commit()
    await session.refresh(user)

    return {
        "id": str(user.id),
        "email": user.email,
        "username": user.username,
        "name": f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
        "is_active": user.is_active,
    }


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    http_request: Request,
    background: BackgroundTasks,
    current_user: TokenData = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Delete user (users:manage)"""
    user = await _get_user(session, user_id)
    ensure_can_manage(current_user, user)
    if user.id == current_user.user_id:
        raise _forbid("You cannot delete yourself")
    await ensure_other_super_admin_left(session, user)

    record_audit(
        session,
        current_user,
        "user.delete",
        "user",
        user.id,
        payload=user_audit_snapshot(user),
        ip=request_ip(http_request),
    )
    await emit_webhook_events(session, background, ["user.deleted"], "user", user.id, _user_event(user))
    await session.delete(user)
    await session.commit()

    return {"message": "User deleted successfully"}


def _role_response(role: Role, current_user: TokenData) -> dict[str, Any]:
    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
        "permissions": role.permissions,
        "system": role.name in SYSTEM_ROLES,
        "manageable": can_grant(current_user, role),
    }


def _check_grants(current_user: TokenData, permissions: list[str]) -> None:
    unknown = set(permissions).difference(PERMISSIONS)
    if unknown or len(permissions) != len(set(permissions)):
        raise HTTPException(status_code=422, detail="Unknown or duplicate permission")
    if not expand_permissions(permissions) <= current_user.permissions:
        raise _forbid("Cannot grant permissions you do not have")


async def _editable_role(session: AsyncSession, role_id: str, current_user: TokenData) -> Role:
    role = await session.get(Role, role_id, with_for_update=True)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.name in SYSTEM_ROLES or role.name == current_user.role:
        raise _forbid("System roles and your own role cannot be modified")
    ensure_can_grant(current_user, role)
    return role


@router.get("/roles")
async def get_roles(
    current_user: TokenData = Depends(require_permission("roles:manage", "users:manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """The admin uses this same catalog to render its permissions editor."""
    roles = await session.scalars(select(Role).order_by(Role.name))
    return {
        "items": [_role_response(role, current_user) for role in roles],
        "available_permissions": PERMISSIONS,
        "grantable_permissions": sorted(current_user.permissions),
        "implied_permissions": IMPLIED_PERMISSIONS,
    }


@router.post("/roles")
async def create_role(
    data: RoleCreate,
    request: Request,
    current_user: TokenData = Depends(require_permission("roles:manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    name = data.name.strip()
    if not name or name == "machine":
        raise HTTPException(status_code=422, detail="Invalid role name")
    if await session.scalar(select(Role.id).where(Role.name == name)):
        raise HTTPException(status_code=400, detail="Role already exists")

    _check_grants(current_user, data.permissions)
    if name in SYSTEM_ROLES:
        # Only root may repair a missing built-in, always with its fixed policy.
        if current_user.role != SUPER_ADMIN or data.permissions:
            raise _forbid("System roles cannot be customized")
    role = Role(
        name=name, description=data.description,
        permissions=SYSTEM_ROLES.get(name, data.permissions),
    )
    session.add(role)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Role already exists") from exc
    result = _role_response(role, current_user)
    record_audit(session, current_user, "role.create", "role", role.id, result, request_ip(request))
    return result


@router.patch("/roles/{role_id}")
async def update_role(
    role_id: str,
    data: RoleUpdate,
    request: Request,
    current_user: TokenData = Depends(require_permission("roles:manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    role = await _editable_role(session, role_id, current_user)
    before = _role_response(role, current_user)
    if data.permissions is not None:
        _check_grants(current_user, data.permissions)
        role.permissions = data.permissions
    if "description" in data.model_fields_set:
        role.description = data.description
    result = _role_response(role, current_user)
    record_audit(
        session, current_user, "role.update", "role", role.id,
        {"name": role.name, "changes": user_audit_changes(before, result)}, request_ip(request),
    )
    return result


@router.delete("/roles/{role_id}")
async def delete_role(
    role_id: str,
    request: Request,
    current_user: TokenData = Depends(require_permission("roles:manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    role = await _editable_role(session, role_id, current_user)
    if await session.scalar(select(User.id).where(User.role_id == role.id).limit(1)):
        raise HTTPException(status_code=409, detail="Role is still assigned to users")
    record_audit(
        session, current_user, "role.delete", "role", role.id,
        _role_response(role, current_user), request_ip(request),
    )
    await session.delete(role)
    return {"message": "Role deleted successfully"}


@router.get("/settings")
async def get_settings_admin(
    current_user: TokenData = Depends(require_permission("settings:manage")),
    settings: Settings = Depends(get_settings),
) -> SiteSettings:
    """Get site settings"""
    return load_site_settings(settings)


@router.post("/settings")
async def update_settings_admin(
    data: SiteSettings,
    http_request: Request,
    current_user: TokenData = Depends(require_permission("settings:manage")),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> SiteSettings:
    """Update site settings"""
    save_site_settings(settings, data)
    record_audit(
        session,
        current_user,
        "settings.update",
        "settings",
        "site",
        payload=data.model_dump(),
        ip=request_ip(http_request),
    )
    return data
