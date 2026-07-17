"""Favorite service.

`favorite_trackers` is the source of truth; `trackers.is_favorite` is kept in
sync in the same transaction so existing tracker responses stay accurate.
Operations are owner-scoped: a user may only favorite their own trackers.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.favorites.repositories import FavoriteRepository
from app.modules.trackers.models import Tracker
from app.modules.trackers.repositories import TrackerRepository
from app.shared.exceptions import NotFoundError


class FavoriteService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = FavoriteRepository(session)
        self.trackers = TrackerRepository(session)

    async def add(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> Tracker:
        tracker = await self._get_owned(tracker_id, user_id=user_id)
        # Idempotent — favoriting twice is a no-op, not a conflict.
        if not await self.repo.exists(user_id=user_id, tracker_id=tracker_id):
            await self.repo.add(user_id=user_id, tracker_id=tracker_id)
        tracker.is_favorite = True
        await self.session.commit()
        await self.session.refresh(tracker)
        return tracker

    async def remove(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> Tracker:
        tracker = await self._get_owned(tracker_id, user_id=user_id)
        await self.repo.remove(user_id=user_id, tracker_id=tracker_id)
        tracker.is_favorite = False
        await self.session.commit()
        await self.session.refresh(tracker)
        return tracker

    async def list(
        self, *, user_id: uuid.UUID, is_archived: bool | None, sort: str | None = None
    ) -> list[Tracker]:
        return await self.repo.list_trackers(
            user_id=user_id, is_archived=is_archived, sort=sort
        )

    async def _get_owned(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> Tracker:
        tracker = await self.trackers.get_owned(tracker_id, user_id=user_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        return tracker
