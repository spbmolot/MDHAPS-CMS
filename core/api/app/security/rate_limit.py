"""Request rate limiting for /api/*, per client IP.

A fixed window counter in Redis: RATE_LIMIT_REQUESTS requests per
RATE_LIMIT_WINDOW_SECONDS, then 429 with Retry-After until the window ends.

Not limited:
- anything outside /api/ (uploaded files, docs) and the health checks;
- RATE_LIMIT_EXEMPT_IPS (loopback by default): the theme renders pages on the
  server and calls the API from 127.0.0.1 for every visitor.

Behind a reverse proxy the client IP comes from X-Forwarded-For, which uvicorn
trusts from 127.0.0.1 (--proxy-headers). Without that every request would look
like loopback and nothing would be limited.

If Redis is down the check is skipped (logged at most once a minute).
"""

import asyncio
import time

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import Settings
from app.core.logging import get_logger
from app.core.redis import get_redis

logger = get_logger(__name__)

EXEMPT_PATH_PREFIXES = ("/api/health",)
_LOG_EVERY_SECONDS = 60


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.limit = settings.rate_limit_requests
        self.window = settings.rate_limit_window_seconds
        self.exempt_ips = set(settings.rate_limit_exempt_ips)
        self._last_warning = 0.0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._applies(scope):
            await self.app(scope, receive, send)
            return

        retry_after = await self._hit(scope["client"][0])
        if retry_after is None:
            await self.app(scope, receive, send)
            return

        response = JSONResponse(
            {"detail": "Too many requests. Try again later."},
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )
        await response(scope, receive, send)

    def _applies(self, scope: Scope) -> bool:
        path = scope["path"]
        if not path.startswith("/api/") or path.startswith(EXEMPT_PATH_PREFIXES):
            return False
        client = scope.get("client")
        return bool(client) and client[0] not in self.exempt_ips

    async def _hit(self, ip: str) -> int | None:
        """Count the request; seconds until the window ends if over the limit, else None."""
        now = time.time()
        window_start = int(now // self.window) * self.window
        key = f"ratelimit:{ip}:{window_start}"
        try:
            pipe = get_redis().pipeline()
            pipe.incr(key)
            pipe.expire(key, self.window + 1)
            # The shared pub/sub connection pool has no read timeout.
            async with asyncio.timeout(2):
                count, _ = await pipe.execute()
        except Exception as e:
            if now - self._last_warning > _LOG_EVERY_SECONDS:
                self._last_warning = now
                logger.warning("Rate limiting skipped: Redis unavailable", error=str(e))
            return None
        if count <= self.limit:
            return None
        return max(int(window_start + self.window - now), 1)
