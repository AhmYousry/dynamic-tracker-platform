"""Streak repository."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.entries.models import TrackerEntry
from app.modules.streaks.models import TrackerStreak


class StreakRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_tracker(self, tracker_id: uuid.UUID) -> TrackerStreak | None:
        stmt = select(TrackerStreak).where(TrackerStreak.tracker_id == tracker_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def entry_dates(self, tracker_id: uuid.UUID) -> list[date]:
        """Distinct UTC calendar dates that have at least one entry."""
        day = func.date(func.timezone("UTC", TrackerEntry.created_at))
        stmt = (
            select(distinct(day))
            .where(TrackerEntry.tracker_id == tracker_id)
            .order_by(day.asc())
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        return list(rows)

    async def get_or_create(self, tracker_id: uuid.UUID) -> TrackerStreak:
        streak = await self.get_by_tracker(tracker_id)
        if streak is None:
            streak = TrackerStreak(tracker_id=tracker_id)
            self.session.add(streak)
            await self.session.flush()
        return streak
