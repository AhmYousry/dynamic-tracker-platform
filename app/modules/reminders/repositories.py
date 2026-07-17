"""Reminder repository — owner-scoped reads + the system-wide due query."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select

from app.modules.reminders.models import Reminder
from app.shared.query import parse_sort
from app.shared.repository import BaseRepository

_REMINDER_SORTS = {
    "created_at": Reminder.created_at,
    "reminder_time": Reminder.reminder_time,
    "title": Reminder.title,
    "next_fire_at": Reminder.next_fire_at,
}


class ReminderRepository(BaseRepository[Reminder]):
    model = Reminder

    async def get_owned(
        self, reminder_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> Reminder | None:
        stmt = (
            select(Reminder)
            .where(Reminder.id == reminder_id)
            .where(Reminder.user_id == user_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self,
        *,
        user_id: uuid.UUID,
        tracker_id: uuid.UUID | None,
        enabled: bool | None,
        sort: str | None = None,
    ) -> list[Reminder]:
        stmt = select(Reminder).where(Reminder.user_id == user_id)
        if tracker_id is not None:
            stmt = stmt.where(Reminder.tracker_id == tracker_id)
        if enabled is not None:
            stmt = stmt.where(Reminder.enabled.is_(enabled))
        order_by = parse_sort(
            sort,
            allowed=_REMINDER_SORTS,
            default="-created_at",
            tiebreaker=Reminder.id,
        )
        stmt = stmt.order_by(*order_by)
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_due(self, *, now: datetime, limit: int = 500) -> list[Reminder]:
        """Enabled reminders whose next_fire_at has arrived. Not user-scoped —
        this is the worker's view across all users."""
        stmt = (
            select(Reminder)
            .where(Reminder.enabled.is_(True))
            .where(Reminder.next_fire_at.is_not(None))
            .where(Reminder.next_fire_at <= now)
            .order_by(Reminder.next_fire_at.asc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())
