"""Redis-backed sliding-window rate limiter.

Keyed by client IP for unauthenticated routes; authenticated routes should be
rate-limited per-user via a dedicated dependency once auth is in place.

Algorithm: fixed 60-second window per key using INCR + EXPIRE. Cheap, accurate
enough for abuse protection, and survives across worker processes because Redis
is the source of truth.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_WINDOW_SECONDS = 60
_EXEMPT_PATHS: frozenset[str] = frozenset({"/health", "/health/ready", "/health/live"})


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if not settings.rate_limit_enabled or request.url.path in _EXEMPT_PATHS:
            return await call_next(request)

        redis: Redis | None = getattr(request.app.state, "redis", None)
        if redis is None:
            # If Redis isn't wired up yet (e.g. during tests), fail open.
            return await call_next(request)

        identity = self._identity(request)
        key = f"ratelimit:{identity}:{request.url.path}"
        limit = settings.rate_limit_per_minute

        try:
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, _WINDOW_SECONDS)
        except Exception:
            # A Redis outage must not take down the API — log and fail open.
            logger.warning("rate_limit_redis_error", path=request.url.path)
            return await call_next(request)

        if count > limit:
            retry_after = await redis.ttl(key)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "rate_limit_exceeded",
                    "detail": f"Limit is {limit} requests per minute.",
                },
                headers={"Retry-After": str(max(retry_after, 1))},
            )

        return await call_next(request)

    @staticmethod
    def _identity(request: Request) -> str:
        # Honor X-Forwarded-For when the API is behind a proxy; fall back to
        # the immediate peer.
        fwd = request.headers.get("X-Forwarded-For")
        if fwd:
            return fwd.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
