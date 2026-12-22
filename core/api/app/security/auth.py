"""JWT Authentication module"""

from datetime import datetime, timedelta, timezone
from math import ceil
from typing import Optional
import hashlib
import secrets

import bcrypt
import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
import redis.asyncio as redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.db.core_models import Role, User
from app.db.models.api_key import APIKey
from app.db.session import get_session
from app.security.permissions import PERMISSIONS, issuer_allows, key_permissions, role_permissions

logger = get_logger(__name__)

# Bearer token scheme
_bearer = HTTPBearer(auto_error=False)

# Redis client for token blacklist
_redis_client: Optional[redis.Redis] = None


def _get_redis_client(redis_url: str) -> redis.Redis:
    """Get or create Redis client for token blacklist"""
    global _redis_client
    if _redis_client is None:
        # Short timeouts: an unreachable Redis must not hang every request
        _redis_client = redis.from_url(
            redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2
        )
    return _redis_client


def _token_hash(token: str) -> str:
    """Create a hash of the token for storage"""
    return hashlib.sha256(token.encode()).hexdigest()


async def blacklist_token(token: str, redis_url: str, expires_seconds: int) -> None:
    """Add a token to the blacklist with TTL"""
    client = _get_redis_client(redis_url)
    token_id = _token_hash(token)
    await client.setex(f"jwt_blacklist:{token_id}", expires_seconds, "1")


class TokenData(BaseModel):
    """Token payload data"""
    user_id: str
    email: str
    role: str
    exp: datetime
    auth_type: str = "user"
    scopes: list[str] = Field(default_factory=list)
    api_key_id: Optional[str] = None
    api_key_name: Optional[str] = None
    permissions: set[str] = Field(default_factory=set)

    def can(self, permission: str) -> bool:
        return permission in self.permissions


class TokenPair(BaseModel):
    """Access and refresh token pair"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its bcrypt hash (same format passlib produced)"""
    try:
        return bcrypt.checkpw(plain_password.encode(), hashed_password.encode())
    except ValueError:  # malformed hash
        return False


def hash_password(password: str) -> str:
    """Hash a password"""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


# Compared against when the user does not exist, so a login for an unknown
# email takes as long as one with a wrong password (no user enumeration).
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def verify_password_timing_safe(plain_password: str, hashed_password: str | None) -> bool:
    if hashed_password is None:
        verify_password(plain_password, _DUMMY_HASH)
        return False
    return verify_password(plain_password, hashed_password)


def _issued_at() -> float:
    """Fractional seconds (allowed for NumericDate): a login and a password change
    within the same second must still be ordered, see validate_token_state."""
    return datetime.now(timezone.utc).timestamp()


def create_access_token(
    data: dict,
    settings: Settings,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a JWT access token"""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

    jti = secrets.token_urlsafe(16)
    to_encode.update({"exp": expire, "iat": _issued_at(), "type": "access", "jti": jti})

    encoded_jwt = jwt.encode(
        to_encode,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    return encoded_jwt


def create_refresh_token(
    data: dict,
    settings: Settings,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a JWT refresh token"""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            days=settings.jwt_refresh_token_expire_days
        )

    jti = secrets.token_urlsafe(16)
    to_encode.update({"exp": expire, "iat": _issued_at(), "type": "refresh", "jti": jti})

    encoded_jwt = jwt.encode(
        to_encode,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    return encoded_jwt


def create_token_pair(user_id: str, email: str, role: str, settings: Settings) -> TokenPair:
    """Create both access and refresh tokens"""
    token_data = {
        "sub": user_id,
        "email": email,
        "role": role,
    }

    access_token = create_access_token(token_data, settings)
    refresh_token = create_refresh_token(token_data, settings)

    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
    )


def decode_token(token: str, settings: Settings) -> dict:
    """Decode and validate a JWT token"""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


async def revoke_token(token: str, payload: dict, settings: Settings) -> None:
    """Blacklist a token until it would have expired anyway"""
    # Redis EX accepts whole seconds. Rounding down reopens the last fraction
    # of the signed token's lifetime after logout.
    ttl = ceil(payload.get("exp", 0) - datetime.now(timezone.utc).timestamp())
    if ttl > 0:
        await blacklist_token(token, settings.redis_url, ttl)


async def consume_token(token: str, payload: dict, settings: Settings) -> bool:
    """Atomically revoke a single-use token. False if it was already revoked or used.

    Without Redis single use cannot be enforced, so this raises RedisError
    (answered with 503): the client signs in again instead.
    """
    ttl = max(ceil(payload.get("exp", 0) - datetime.now(timezone.utc).timestamp()), 1)
    client = _get_redis_client(settings.redis_url)
    return bool(await client.set(f"jwt_blacklist:{_token_hash(token)}", "1", ex=ttl, nx=True))


def _password_changed_key(user_id: str) -> str:
    return f"password_changed:{user_id}"


async def mark_password_changed(user_id: str, settings: Settings) -> None:
    """Invalidate every token of this user issued before now.

    Kept in Redis for as long as a refresh token can live, so no schema change
    is needed; tokens without "iat" (issued before this existed) are rejected too.
    """
    ttl = settings.jwt_refresh_token_expire_days * 24 * 3600
    now = datetime.now(timezone.utc).timestamp()
    await _get_redis_client(settings.redis_url).set(_password_changed_key(user_id), now, ex=ttl)


async def validate_token_state(
    token: str, payload: dict, settings: Settings, *, paired_access: str | None = None
) -> None:
    """Reject revoked tokens and tokens issued before the user's last password change.

    One Redis round trip for all checks, since this runs on every request.
    A browser pair must pass both revocation checks even during development.
    """
    client = _get_redis_client(settings.redis_url)
    keys = [f"jwt_blacklist:{_token_hash(token)}"]
    if paired_access is not None:
        keys.append(f"jwt_blacklist:{_token_hash(paired_access)}")
    try:
        *revocations, changed_at = await client.mget(
            *keys, _password_changed_key(payload.get("sub", ""))
        )
    except RedisError as e:
        if not settings.is_development or paired_access is not None:
            raise
        logger.warning("Token revocation check skipped: Redis unavailable", error=str(e))
        return
    if any(revocations):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if changed_at is not None and float(payload.get("iat", 0)) < float(changed_at):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session ended after a password change",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _invalid_api_key() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired API key",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
    """SQLite returns naive datetimes even for timezone=True columns."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


async def _authenticate_api_key(key: str, session: AsyncSession) -> TokenData:
    """Resolve an API key to its machine principal and touch last_used_at."""
    row = (await session.execute(
        select(APIKey, Role.name, Role.permissions)
        .join(User, APIKey.created_by == User.id)
        .join(Role, User.role_id == Role.id)
        .where(
            APIKey.key_hash == _token_hash(key),
            APIKey.revoked_at.is_(None),
            User.is_active.is_(True),
        )
    )).one_or_none()
    if row is None:
        raise _invalid_api_key()
    api_key, creator_role, grants = row
    # Do not let a delegated key outlive the authority of its issuer.
    permissions = key_permissions(api_key.scopes or [])
    if not issuer_allows(creator_role, grants, permissions):
        raise _invalid_api_key()

    now = datetime.now(timezone.utc)
    expires_at = _as_utc(api_key.expires_at)
    if expires_at is not None and expires_at <= now:
        raise _invalid_api_key()

    last_used_at = _as_utc(api_key.last_used_at)
    if last_used_at is None or (now - last_used_at).total_seconds() >= 60:
        api_key.last_used_at = now
        await session.flush()

    return TokenData(
        user_id=api_key.created_by,
        email=f"api-key:{api_key.id}",
        role="machine",
        exp=expires_at or now,
        auth_type="api_key",
        scopes=api_key.scopes or [],
        permissions=permissions,
        api_key_id=api_key.id,
        api_key_name=api_key.name,
    )


async def _authenticate_jwt(token: str, settings: Settings, session: AsyncSession) -> TokenData:
    """Use the JWT for identity. Live grants, role and account status come from the database."""
    payload = decode_token(token, settings)

    # Check token blacklist
    await validate_token_state(token, payload, settings)

    # Check token type
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    exp = payload.get("exp")

    if not user_id or not isinstance(exp, int | float):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )

    row = (await session.execute(
        select(User.email, Role.name, Role.permissions)
        .join(Role, User.role_id == Role.id)
        .where(User.id == user_id, User.is_active.is_(True))
    )).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User unavailable",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenData(
        user_id=user_id,
        email=row.email,
        role=row.name,
        permissions=role_permissions(row.name, row.permissions),
        exp=datetime.fromtimestamp(exp, tz=timezone.utc),
    )


async def _get_current_principal(
    credentials: Optional[HTTPAuthorizationCredentials],
    x_api_key: Optional[str],
    session: AsyncSession,
    settings: Settings,
    *,
    required: bool,
) -> Optional[TokenData]:
    """Authenticate either an API key or a JWT; X-API-Key wins over Bearer."""
    if x_api_key is not None:
        return await _authenticate_api_key(x_api_key, session)

    if credentials is None:
        if not required:
            return None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    if token.startswith("mk_"):
        return await _authenticate_api_key(token, session)
    return await _authenticate_jwt(token, settings, session)


async def bearer_scheme(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> Optional[HTTPAuthorizationCredentials]:
    """Resolve browser credentials once, including for GraphQL and plugin callbacks."""
    from app.security.browser import SESSION_HEADER, browser_tokens, check_browser_request, check_store

    browser = SESSION_HEADER in request.headers
    if browser:
        check_browser_request(request, settings)
        tokens = await browser_tokens(request, settings)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=tokens.access_token)
    if (
        not settings.is_development and request.method not in ("GET", "HEAD", "OPTIONS")
        and (credentials or "x-api-key" in request.headers)
    ):
        # A read-only store also prevents revocation, even if MGET succeeds.
        await check_store(settings)
    return credentials


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenData:
    """Get current principal from a JWT token or an API key."""
    principal = await _get_current_principal(
        credentials, x_api_key, session, settings, required=True
    )
    assert principal is not None  # required=True raises instead
    return principal


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Optional[TokenData]:
    """Get current principal if credentials are sent, None for anonymous requests.

    An invalid or expired credential is a 401, not an anonymous request: otherwise a
    client whose token expired would silently get public data (no drafts)
    instead of refreshing its session.
    """
    return await _get_current_principal(
        credentials, x_api_key, session, settings, required=False
    )


def require_human_user(current_user: TokenData = Depends(get_current_user)) -> TokenData:
    """Reject machine credentials on user-session endpoints.

    API keys carry the creating user's id only as a legacy attribution/ownership
    compatibility value for content rows. They are not a user session and must
    never expose or mutate that user's profile, password or tokens.
    """
    if current_user.auth_type == "api_key":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API keys cannot use user session endpoints",
        )
    return current_user


def bearer_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[str]:
    """The raw bearer token of the request (plugins call the API as the same user)."""
    return credentials.credentials if credentials else None


def require_permission(permission: str, *alternatives: str):
    """Require a named permission, accepting any specified alternative."""
    choices = {permission, *alternatives}
    if not choices.issubset(PERMISSIONS):
        raise ValueError(f"Unknown permission: {choices.difference(PERMISSIONS)}")

    async def check(current_user: TokenData = Depends(get_current_user)) -> TokenData:
        if current_user.permissions.isdisjoint(choices):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return check
