"""Entry repository — owner-scoped reads + paginated listing."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.entries.models import TrackerEntry
from app.shared.query import parse_sort
from app.shared.repository import BaseRepository

_ENTRY_SORTS = {"created_at": TrackerEntry.created_at}


class TrackerEntryRepository(BaseRepository[TrackerEntry]):
    model = TrackerEntry

    async def get_owned(
        self, entry_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> TrackerEntry | None:
        stmt = (
            select(TrackerEntry)
            .where(TrackerEntry.id == entry_id)
            .where(TrackerEntry.user_id == user_id)
            .options(selectinload(TrackerEntry.values))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_tracker(
        self,
        *,
        tracker_id: uuid.UUID,
        user_id: uuid.UUID,
        sort: str | None = None,
        offset: int,
        limit: int,
    ) -> tuple[list[TrackerEntry], int]:
        conditions = [
            TrackerEntry.tracker_id == tracker_id,
            TrackerEntry.user_id == user_id,
        ]
        base = select(TrackerEntry).where(*conditions)

        count_stmt = select(func.count()).select_from(base.subquery())
        total = int((await self.session.execute(count_stmt)).scalar_one())

        order_by = parse_sort(
            sort,
            allowed=_ENTRY_SORTS,
            default="-created_at",
            tiebreaker=TrackerEntry.id,
        )
        page_stmt = (
            base.order_by(*order_by)
            .offset(offset)
            .limit(limit)
            .options(selectinload(TrackerEntry.values))
        )
        items = list((await self.session.execute(page_stmt)).scalars().all())
        return items, total
