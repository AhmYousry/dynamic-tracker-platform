"""Security headers middleware.

Adds a set of conservative response headers that protect against common
browser-side attacks. CSP is intentionally not set here — it belongs on the
edge / frontend deployment where the resource origins are known.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)

        headers = response.headers
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        # Advertise the running API version on every response.
        headers.setdefault("X-API-Version", settings.app_version)

        # HSTS only makes sense over HTTPS — set it in non-local environments
        # where TLS is terminated upstream.
        if not settings.is_local:
            headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )

        return response
