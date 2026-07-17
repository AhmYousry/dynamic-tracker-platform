"""Favorite repository."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.favorites.models import FavoriteTracker
from app.modules.trackers.models import Tracker
from app.shared.query import parse_sort

_FAVORITE_SORTS = {
    "created_at": Tracker.created_at,
    "updated_at": Tracker.updated_at,
    "name": Tracker.name,
}


class FavoriteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def exists(self, *, user_id: uuid.UUID, tracker_id: uuid.UUID) -> bool:
        stmt = select(FavoriteTracker.id).where(
            FavoriteTracker.user_id == user_id,
            FavoriteTracker.tracker_id == tracker_id,
        )
        return (await self.session.execute(stmt)).first() is not None

    async def add(self, *, user_id: uuid.UUID, tracker_id: uuid.UUID) -> FavoriteTracker:
        favorite = FavoriteTracker(user_id=user_id, tracker_id=tracker_id)
        self.session.add(favorite)
        await self.session.flush()
        return favorite

    async def remove(self, *, user_id: uuid.UUID, tracker_id: uuid.UUID) -> int:
        stmt = delete(FavoriteTracker).where(
            FavoriteTracker.user_id == user_id,
            FavoriteTracker.tracker_id == tracker_id,
        )
        result = await self.session.execute(stmt)
        return result.rowcount or 0

    async def list_trackers(
        self, *, user_id: uuid.UUID, is_archived: bool | None, sort: str | None = None
    ) -> list[Tracker]:
        stmt = (
            select(Tracker)
            .join(FavoriteTracker, FavoriteTracker.tracker_id == Tracker.id)
            .where(FavoriteTracker.user_id == user_id)
        )
        if is_archived is not None:
            stmt = stmt.where(Tracker.is_archived.is_(is_archived))
        order_by = parse_sort(
            sort,
            allowed=_FAVORITE_SORTS,
            default="-created_at",
            tiebreaker=Tracker.id,
        )
        stmt = stmt.order_by(*order_by)
        return list((await self.session.execute(stmt)).scalars().all())
