"""Authentication API endpoints"""

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.appearance import router as appearance_router
from app.config import Settings, get_settings
from app.core.appearance import InterfaceLocale, InterfaceTheme
from app.core.logging import get_logger
from app.db.session import get_session
from app.db.repositories.user import UserRepository
from app.schemas.fleet import FleetAccess
from app.services.fleet import context as fleet_context
from app.security.auth import (
    TokenData,
    TokenPair,
    create_token_pair,
    decode_token,
    consume_token,
    hash_password,
    mark_password_changed,
    require_human_user,
    validate_token_state,
    verify_password,
    revoke_token,
    verify_password_timing_safe,
)
from app.security.permissions import role_permissions
from app.security.browser import (
    browser_tokens, check_browser_request, check_store, clear_cookie, end_browser_session,
    reject_browser_request, save_browser_session,
)
from app.services.audit import record_audit, request_ip
from app.security.login_throttle import (
    check_login_allowed,
    record_login_failure,
    record_login_success,
)

logger = get_logger(__name__)
router = APIRouter()
browser = APIRouter(prefix="/session", dependencies=[Depends(check_browser_request)])
external = [Depends(reject_browser_request)]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=72)  # bcrypt uses 72 bytes


class UserResponse(BaseModel):
    id: str
    fleet: FleetAccess | None = None
    email: str
    username: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    accent_color: str | None = None
    theme: InterfaceTheme | None = None
    locale: InterfaceLocale | None = None
    role: str
    permissions: list[str]
    is_active: bool
    created_at: datetime


@router.post("/login", response_model=LoginResponse, dependencies=external)
async def login(
    request: LoginRequest,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    """
    Login with email and password.
    Returns JWT access and refresh tokens.
    """
    if not settings.is_development:
        await check_store(settings)
    try:
        await check_login_allowed(http_request, request.email)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            record_audit(
                session,
                None,
                "auth.login",
                "auth",
                None,
                payload={"email": request.email, "outcome": "failure", "reason": "throttled"},
                ip=request_ip(http_request),
            )
            await session.commit()
        raise

    user_repo = UserRepository(session)
    user = await user_repo.get_by_email(request.email)

    # Same work and same answer whether or not the email exists
    password_ok = verify_password_timing_safe(
        request.password, user.password_hash if user else None
    )
    if not user or not password_ok:
        await record_login_failure(http_request, request.email)
        record_audit(
            session,
            None,
            "auth.login",
            "auth",
            None,
            payload={"email": request.email, "outcome": "failure", "reason": "invalid_credentials"},
            ip=request_ip(http_request),
        )
        await session.commit()
        # Security audit trail for brute-force detection; never log the password
        logger.warning(
            "Failed login attempt",
            email=request.email,
            ip=http_request.client.host if http_request.client else "unknown",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    await record_login_success(http_request, request.email)

    if not user.is_active:
        record_audit(
            session,
            None,
            "auth.login",
            "auth",
            None,
            payload={"email": request.email, "outcome": "failure", "reason": "disabled"},
            ip=request_ip(http_request),
        )
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    # Update last login
    user.last_login = datetime.now(timezone.utc)
    record_audit(
        session,
        user,
        "auth.login",
        "auth",
        user.id,
        payload={"email": user.email, "outcome": "success"},
        ip=request_ip(http_request),
    )
    await session.commit()

    # Create tokens
    tokens = create_token_pair(
        user_id=user.id,
        email=user.email,
        role=user.role.name,
        settings=settings,
    )

    permissions = role_permissions(user.role.name, user.role.permissions)
    access = await run_in_threadpool(fleet_context, settings.fleet_dir, user.role.name, permissions)
    return LoginResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type=tokens.token_type,
        user={
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role": user.role.name,
            "permissions": sorted(permissions),
            "fleet": access.model_dump() if access else None,
        },
    )


@router.post("/refresh", response_model=TokenPair, dependencies=external)
async def refresh_token(
    request: RefreshRequest,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenPair:
    """
    Refresh access token using refresh token.

    Refresh tokens are single-use: the presented one is revoked and a new pair
    is issued, so a stolen token stops working once the real client refreshes.
    """
    payload = decode_token(request.refresh_token, settings)

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    await validate_token_state(request.refresh_token, payload, settings)
    if not await consume_token(request.refresh_token, payload, settings):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    user_id = payload.get("sub")
    user_repo = UserRepository(session)
    user = await user_repo.get_by_id_with_role(user_id)

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or disabled",
        )

    return create_token_pair(
        user_id=user.id,
        email=user.email,
        role=user.role.name,
        settings=settings,
    )


@router.post("/logout", dependencies=external)
async def logout(
    request: Request,
    body: Optional[LogoutRequest] = None,
    current_user: TokenData = Depends(require_human_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """
    Logout endpoint.
    Revokes the access token and, if sent, the refresh token of this session.
    """
    to_revoke = []
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        to_revoke.append((token, decode_token(token, settings)))

    if body and body.refresh_token:
        refresh_payload = decode_token(body.refresh_token, settings)
        if refresh_payload.get("type") == "refresh" and refresh_payload.get("sub") == current_user.user_id:
            to_revoke.append((body.refresh_token, refresh_payload))

    try:
        for token, payload in to_revoke:
            await revoke_token(token, payload, settings)
    except RedisError as e:
        if not settings.is_development:
            raise
        # The client drops its tokens anyway; they just stay valid until they expire
        logger.warning("Logout without revocation: Redis unavailable", error=str(e))

    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: TokenData = Depends(require_human_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """
    Get current authenticated user info.
    """
    user_repo = UserRepository(session)
    user = await user_repo.get_by_id_with_role(current_user.user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return UserResponse(
        fleet=await run_in_threadpool(
            fleet_context, settings.fleet_dir, current_user.role, current_user.permissions
        ),
        id=user.id,
        email=user.email,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        accent_color=user.accent_color,
        theme=user.theme,
        locale=user.locale,
        role=user.role.name,
        permissions=sorted(current_user.permissions),
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/change-password", response_model=TokenPair, dependencies=external)
async def change_password(
    request: ChangePasswordRequest,
    http_request: Request,
    current_user: TokenData = Depends(require_human_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenPair:
    """
    Change the current user's password.
    Ends every other session of this user and returns a new token pair for this one.
    """
    user = await UserRepository(session).get_by_id_with_role(current_user.user_id)
    if not user or not verify_password(request.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    if request.new_password == request.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from the current one",
        )

    # Mark first: if Redis is down this fails (503) before the password changes,
    # rather than changing it while old sessions stay valid
    await mark_password_changed(user.id, settings)
    user.password_hash = hash_password(request.new_password)
    record_audit(
        session,
        current_user,
        "auth.password_change",
        "user",
        user.id,
        payload={"changed": True},
        ip=request_ip(http_request),
    )
    await session.commit()

    return create_token_pair(
        user_id=user.id,
        email=user.email,
        role=user.role.name,
        settings=settings,
    )


@browser.post("/login")
async def browser_login(
    request: LoginRequest,
    http_request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if settings.is_development:
        # Unlike direct API clients, the browser always needs server-side storage.
        await check_store(settings)
    result = await login(request, http_request, session, settings)
    tokens = TokenPair(access_token=result.access_token, refresh_token=result.refresh_token)
    await save_browser_session(http_request, response, tokens, settings, rotate=False)
    return {"user": result.user}


@browser.post("/refresh")
async def browser_refresh(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    previous = await browser_tokens(request, settings)
    tokens = await refresh_token(RefreshRequest(refresh_token=previous.refresh_token), session, settings)
    await save_browser_session(request, response, tokens, settings, rotate=True)
    return {"message": "Session refreshed"}


@browser.post("/logout")
async def browser_logout(
    request: Request, response: Response, settings: Settings = Depends(get_settings)
) -> dict[str, str]:
    await end_browser_session(request, settings)
    clear_cookie(response, settings)
    return {"message": "Logged out successfully"}


@browser.post("/change-password")
async def browser_change_password(
    request: ChangePasswordRequest,
    http_request: Request,
    response: Response,
    current_user: TokenData = Depends(require_human_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    tokens = await change_password(request, http_request, current_user, session, settings)
    await save_browser_session(http_request, response, tokens, settings, rotate=True)
    return {"message": "Password changed"}


router.include_router(browser)
router.include_router(appearance_router)
