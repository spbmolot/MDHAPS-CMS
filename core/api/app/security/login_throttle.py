"""Brute-force protection for /auth/login.

Only failed attempts are counted, in Redis:
- per client IP and email: MAX_PER_ACCOUNT failures lock that pair for the window;
- per client IP: MAX_PER_IP failures across all emails (password spraying).
A successful login clears the IP+email counter. Locking by email alone is avoided
on purpose: it would let anyone lock a real admin out.

Behind a reverse proxy the client IP comes from X-Forwarded-For, which uvicorn
trusts from 127.0.0.1 by default (see --forwarded-allow-ips).

Only development permits logging in without Redis.
"""

import asyncio
import hashlib

from fastapi import HTTPException, Request, status

from app.config import get_settings
from app.core.logging import get_logger
from app.core.redis import get_redis

logger = get_logger(__name__)

WINDOW_SECONDS = 15 * 60
MAX_PER_ACCOUNT = 5
MAX_PER_IP = 30


def _throttle_unavailable(error: Exception) -> None:
    logger.error("Login throttle unavailable", error=str(error))
    if not get_settings().is_development:
        raise HTTPException(status_code=503, detail="Login temporarily unavailable") from error


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _keys(request: Request, email: str) -> tuple[str, str]:
    ip = _client_ip(request)
    account = hashlib.sha256(f"{ip}|{email.strip().lower()}".encode()).hexdigest()
    return f"login_fail:acct:{account}", f"login_fail:ip:{ip}"


def _too_many(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many failed login attempts. Try again later.",
        headers={"Retry-After": str(max(retry_after, 1))},
    )


async def check_login_allowed(request: Request, email: str) -> None:
    """Raise 429 if this client already failed too often."""
    account_key, ip_key = _keys(request, email)
    try:
        async with asyncio.timeout(2):
            redis = get_redis()
            account_fails, ip_fails = await redis.mget(account_key, ip_key)
            if int(account_fails or 0) >= MAX_PER_ACCOUNT:
                raise _too_many(await redis.ttl(account_key))
            if int(ip_fails or 0) >= MAX_PER_IP:
                raise _too_many(await redis.ttl(ip_key))
    except HTTPException:
        raise
    except Exception as e:
        _throttle_unavailable(e)


async def record_login_failure(request: Request, email: str) -> None:
    try:
        redis = get_redis()
        pipe = redis.pipeline()
        for key in _keys(request, email):
            pipe.incr(key)
            pipe.expire(key, WINDOW_SECONDS, nx=True)  # window starts at the first failure
        async with asyncio.timeout(2):
            await pipe.execute()
    except Exception as e:
        _throttle_unavailable(e)


async def record_login_success(request: Request, email: str) -> None:
    try:
        account_key, _ = _keys(request, email)
        async with asyncio.timeout(2):
            await get_redis().delete(account_key)
    except Exception as e:
        _throttle_unavailable(e)
