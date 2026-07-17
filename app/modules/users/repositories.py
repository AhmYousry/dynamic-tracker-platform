"""User repositories — `users` and `user_preferences`."""

from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User, UserPreferences
from app.shared.repository import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower())
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def email_or_username_exists(self, *, email: str, username: str) -> bool:
        """Single round-trip duplicate check used by registration."""
        stmt = select(User.id).where(
            or_(User.email == email.lower(), User.username == username)
        )
        return (await self.session.execute(stmt)).first() is not None


class UserPreferencesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_user(self, user_id: uuid.UUID) -> UserPreferences | None:
        stmt = select(UserPreferences).where(UserPreferences.user_id == user_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_or_create(self, user_id: uuid.UUID) -> UserPreferences:
        """Lazily create a preferences row on first access (defaults applied)."""
        prefs = await self.get_by_user(user_id)
        if prefs is None:
            prefs = UserPreferences(user_id=user_id)
            self.session.add(prefs)
            await self.session.flush()
        return prefs
