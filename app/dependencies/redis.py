"""Redis dependency.

The pool is created once in the app lifespan and stored on `app.state.redis`.
Routes get a thin `Redis` client view that pulls from the shared pool.
"""

from __future__ import annotations

from fastapi import Request
from redis.asyncio import Redis


def get_redis(request: Request) -> Redis:
    redis: Redis | None = getattr(request.app.state, "redis", None)
    if redis is None:
        raise RuntimeError("Redis client is not initialized — check app lifespan.")
    return redis
