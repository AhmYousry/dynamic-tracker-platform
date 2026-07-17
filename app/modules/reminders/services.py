"""Reminder services.

`ReminderService` covers owner-scoped CRUD + enable/disable and keeps
`next_fire_at` in sync with the schedule. `ReminderDispatchService` is the
worker-facing service that delivers due reminders through a notification
channel and reschedules them.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reminders.channels import (
    NotificationChannel,
    ReminderNotification,
    get_notification_channel,
)
from app.modules.reminders.models import Reminder, ReminderRepeat
from app.modules.reminders.repositories import ReminderRepository
from app.modules.reminders.schemas import (
    ReminderCreate,
    ReminderUpdate,
    _validate_schedule,
)
from app.modules.reminders.scheduler import compute_next_fire
from app.modules.trackers.repositories import TrackerRepository
from app.shared.exceptions import NotFoundError, ValidationError


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ReminderService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = ReminderRepository(session)
        self.trackers = TrackerRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────

    async def get(self, reminder_id: uuid.UUID, *, user_id: uuid.UUID) -> Reminder:
        reminder = await self.repo.get_owned(reminder_id, user_id=user_id)
        if reminder is None:
            raise NotFoundError("Reminder not found.")
        return reminder

    async def list(
        self,
        *,
        user_id: uuid.UUID,
        tracker_id: uuid.UUID | None,
        enabled: bool | None,
        sort: str | None = None,
    ) -> list[Reminder]:
        return await self.repo.list_for_user(
            user_id=user_id, tracker_id=tracker_id, enabled=enabled, sort=sort
        )

    # ── Create / update / delete ──────────────────────────────────────────

    async def create(self, payload: ReminderCreate, *, user_id: uuid.UUID) -> Reminder:
        await self._validate_tracker(payload.tracker_id, user_id=user_id)

        reminder = Reminder(
            user_id=user_id,
            tracker_id=payload.tracker_id,
            title=payload.title,
            reminder_time=payload.reminder_time,
            repeat_type=payload.repeat_type,
            day_of_week=payload.day_of_week,
            day_of_month=payload.day_of_month,
            enabled=payload.enabled,
        )
        reminder.next_fire_at = self._schedule(reminder)
        await self.repo.add(reminder)
        await self.session.commit()
        await self.session.refresh(reminder)
        return reminder

    async def update(
        self, reminder_id: uuid.UUID, payload: ReminderUpdate, *, user_id: uuid.UUID
    ) -> Reminder:
        reminder = await self.get(reminder_id, user_id=user_id)
        data = payload.model_dump(exclude_unset=True)

        if "tracker_id" in data:
            await self._validate_tracker(data["tracker_id"], user_id=user_id)

        for key, value in data.items():
            setattr(reminder, key, value)

        # Validate the merged schedule, then recompute the fire anchor.
        _validate_schedule(
            reminder.repeat_type, reminder.day_of_week, reminder.day_of_month
        )
        reminder.next_fire_at = self._schedule(reminder)

        await self.session.commit()
        await self.session.refresh(reminder)
        return reminder

    async def delete(self, reminder_id: uuid.UUID, *, user_id: uuid.UUID) -> None:
        reminder = await self.get(reminder_id, user_id=user_id)
        await self.repo.delete(reminder)
        await self.session.commit()

    async def set_enabled(
        self, reminder_id: uuid.UUID, *, user_id: uuid.UUID, enabled: bool
    ) -> Reminder:
        reminder = await self.get(reminder_id, user_id=user_id)
        reminder.enabled = enabled
        # Re-anchor on enable; clear the anchor on disable so it can't fire.
        reminder.next_fire_at = self._schedule(reminder) if enabled else None
        await self.session.commit()
        await self.session.refresh(reminder)
        return reminder

    # ── Internals ─────────────────────────────────────────────────────────

    @staticmethod
    def _schedule(reminder: Reminder) -> datetime | None:
        if not reminder.enabled:
            return None
        return compute_next_fire(
            now=_now(),
            reminder_time=reminder.reminder_time,
            repeat=reminder.repeat_type,
            day_of_week=reminder.day_of_week,
            day_of_month=reminder.day_of_month,
        )

    async def _validate_tracker(
        self, tracker_id: uuid.UUID | None, *, user_id: uuid.UUID
    ) -> None:
        if tracker_id is None:
            return
        tracker = await self.trackers.get_owned(tracker_id, user_id=user_id)
        if tracker is None:
            raise ValidationError(
                "tracker_id does not exist or is not yours.",
                details={"tracker_id": str(tracker_id)},
            )


class ReminderDispatchService:
    """Worker-facing dispatcher — invoked on a schedule (cron/Celery beat)."""

    def __init__(
        self,
        session: AsyncSession,
        channel: NotificationChannel | None = None,
    ) -> None:
        self.session = session
        self.repo = ReminderRepository(session)
        self.channel = channel or get_notification_channel()

    async def dispatch_due(self, *, now: datetime | None = None) -> int:
        """Deliver every due reminder and reschedule it. Returns the count sent."""
        moment = now or _now()
        due = await self.repo.list_due(now=moment)

        for reminder in due:
            await self.channel.send(
                ReminderNotification(
                    reminder_id=reminder.id,
                    user_id=reminder.user_id,
                    tracker_id=reminder.tracker_id,
                    title=reminder.title,
                    fired_at=moment,
                )
            )
            # Reschedule from `moment` so a backlog doesn't fire repeatedly.
            reminder.next_fire_at = compute_next_fire(
                now=moment,
                reminder_time=reminder.reminder_time,
                repeat=reminder.repeat_type,
                day_of_week=reminder.day_of_week,
                day_of_month=reminder.day_of_month,
            )

        if due:
            await self.session.commit()
        return len(due)
