"""Attach response headers without buffering the body or creating per-request task groups."""

from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class ResponseHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                self._apply(scope, MutableHeaders(scope=message))
            await send(message)

        await self.app(scope, receive, send_with_headers)

    @staticmethod
    def _apply(scope: Scope, headers: MutableHeaders) -> None:
        request = Request(scope)
        path = scope["path"]
        headers["X-Request-ID"] = str(uuid4())
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["X-XSS-Protection"] = "1; mode=block"
        if (
            path.startswith("/api/auth/")
            or (scope.get("query_string") and "draft_token" in request.query_params)
            or any(key in request.headers for key in ("x-mdhaps-session", "authorization", "x-api-key"))
        ):
            headers["Cache-Control"] = "private, no-store"
        if path.startswith("/api/"):
            # Anonymous and signed-in readers can share a path, never a cached response.
            headers.add_vary_header("X-MDHAPS-Session")
        if path.startswith("/uploads/"):
            # User uploads such as SVGs must never execute scripts on their own.
            headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        if request.headers.get("x-forwarded-proto", scope.get("scheme")) == "https":
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
