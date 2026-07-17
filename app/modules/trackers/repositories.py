"""Tracker repositories.

`TrackerRepository` is owner-scoped by design: every read used by the service
takes a `user_id` so a user can never address another user's tracker. The
`TrackerFieldRepository.bulk_create` helper is also used by template-clone.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.trackers.models import Tracker, TrackerField
from app.shared.query import parse_sort
from app.shared.repository import BaseRepository

# Public sort keys → columns. Anything outside this map is rejected (422).
_TRACKER_SORTS = {
    "created_at": Tracker.created_at,
    "updated_at": Tracker.updated_at,
    "name": Tracker.name,
    "is_favorite": Tracker.is_favorite,
}


class TrackerRepository(BaseRepository[Tracker]):
    model = Tracker

    async def get_owned(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> Tracker | None:
        """Fetch a tracker (with fields) only if it belongs to `user_id`."""
        stmt = (
            select(Tracker)
            .where(Tracker.id == tracker_id)
            .where(Tracker.user_id == user_id)
            .options(selectinload(Tracker.fields))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_owned(
        self,
        *,
        user_id: uuid.UUID,
        search: str | None,
        is_archived: bool | None,
        is_favorite: bool | None,
        sort: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Tracker], int]:
        """List/search/filter/sort a user's trackers. Returns (page_items, total).

        `is_archived`/`is_favorite=None` means "don't filter on that flag".
        """
        conditions = [Tracker.user_id == user_id]
        if is_archived is not None:
            conditions.append(Tracker.is_archived.is_(is_archived))
        if is_favorite is not None:
            conditions.append(Tracker.is_favorite.is_(is_favorite))
        if search:
            conditions.append(Tracker.name.ilike(f"%{search.strip()}%"))

        base = select(Tracker).where(*conditions)

        count_stmt = select(func.count()).select_from(base.subquery())
        total = int((await self.session.execute(count_stmt)).scalar_one())

        order_by = parse_sort(
            sort,
            allowed=_TRACKER_SORTS,
            default="-created_at",
            tiebreaker=Tracker.id,
        )
        page_stmt = base.order_by(*order_by).offset(offset).limit(limit)
        items = list((await self.session.execute(page_stmt)).scalars().all())
        return items, total


class TrackerFieldRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def bulk_create(self, fields: Iterable[TrackerField]) -> list[TrackerField]:
        items = list(fields)
        if not items:
            return []
        self.session.add_all(items)
        await self.session.flush()
        return items
