"""Database session dependency.

Yields a single `AsyncSession` per request. Transaction control is owned by
services (via `async with session.begin():`), keeping route handlers ignorant
of commit/rollback semantics.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import AsyncSessionLocal


async def get_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
