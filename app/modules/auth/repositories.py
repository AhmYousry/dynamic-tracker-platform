"""Refresh-token repository."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import RefreshToken


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        jti: str,
        user_id: uuid.UUID,
        expires_at: datetime,
    ) -> RefreshToken:
        token = RefreshToken(jti=jti, user_id=user_id, expires_at=expires_at)
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_active(self, jti: str) -> RefreshToken | None:
        """Return the row only if it's still usable (not revoked, not expired)."""
        stmt = (
            select(RefreshToken)
            .where(RefreshToken.jti == jti)
            .where(RefreshToken.revoked_at.is_(None))
            .where(RefreshToken.expires_at > datetime.now(timezone.utc))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def revoke(self, jti: str) -> bool:
        """Idempotent revoke. Returns True iff a row was newly revoked."""
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.jti == jti)
            .where(RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        result = await self.session.execute(stmt)
        return (result.rowcount or 0) > 0

    async def revoke_all_for_user(self, user_id: uuid.UUID) -> int:
        """Revoke every active refresh token a user has. Returns count revoked."""
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id)
            .where(RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        result = await self.session.execute(stmt)
        return result.rowcount or 0
