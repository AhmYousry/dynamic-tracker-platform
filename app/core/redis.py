"""Async Redis client factory.

The app holds a single shared ConnectionPool (created in lifespan) and hands
out lightweight `Redis` clients that share that pool. Decoded responses are
strings — binary payloads should explicitly opt-out via a per-call client.
"""

from __future__ import annotations

from redis.asyncio import ConnectionPool, Redis

from app.core.config import settings


def create_redis_pool() -> ConnectionPool:
    return ConnectionPool.from_url(
        settings.redis_url,
        max_connections=settings.redis_max_connections,
        decode_responses=True,
    )


def create_redis_client(pool: ConnectionPool) -> Redis:
    return Redis(connection_pool=pool)
