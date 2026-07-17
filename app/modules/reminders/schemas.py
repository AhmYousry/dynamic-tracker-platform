"""Pydantic schemas for reminders, with schedule validation."""

from __future__ import annotations

import uuid
from datetime import datetime, time

from pydantic import Field, model_validator

from app.modules.reminders.models import ReminderRepeat
from app.shared.schemas import APIModel


def _validate_schedule(
    repeat: ReminderRepeat,
    day_of_week: int | None,
    day_of_month: int | None,
) -> None:
    """Shared rule: the right day field must be present for the repeat type."""
    if repeat is ReminderRepeat.WEEKLY:
        if day_of_week is None:
            raise ValueError("A weekly reminder requires day_of_week (0=Mon … 6=Sun).")
        if day_of_month is not None:
            raise ValueError("A weekly reminder must not set day_of_month.")
    elif repeat is ReminderRepeat.MONTHLY:
        if day_of_month is None:
            raise ValueError("A monthly reminder requires day_of_month (1–31).")
        if day_of_week is not None:
            raise ValueError("A monthly reminder must not set day_of_week.")
    else:  # DAILY
        if day_of_week is not None or day_of_month is not None:
            raise ValueError("A daily reminder must not set day_of_week/day_of_month.")


class ReminderCreate(APIModel):
    tracker_id: uuid.UUID | None = None
    title: str = Field(..., min_length=1, max_length=150)
    reminder_time: time
    repeat_type: ReminderRepeat
    day_of_week: int | None = Field(None, ge=0, le=6, description="0=Mon … 6=Sun")
    day_of_month: int | None = Field(None, ge=1, le=31)
    enabled: bool = True

    @model_validator(mode="after")
    def _check(self) -> "ReminderCreate":
        _validate_schedule(self.repeat_type, self.day_of_week, self.day_of_month)
        return self


class ReminderUpdate(APIModel):
    tracker_id: uuid.UUID | None = None
    title: str | None = Field(None, min_length=1, max_length=150)
    reminder_time: time | None = None
    repeat_type: ReminderRepeat | None = None
    day_of_week: int | None = Field(None, ge=0, le=6)
    day_of_month: int | None = Field(None, ge=1, le=31)
    enabled: bool | None = None
    # Cross-field schedule validation runs in the service against the merged
    # state, since any subset of fields may be supplied here.


class ReminderOut(APIModel):
    id: uuid.UUID
    user_id: uuid.UUID
    tracker_id: uuid.UUID | None
    title: str
    reminder_time: time
    repeat_type: ReminderRepeat
    day_of_week: int | None
    day_of_month: int | None
    enabled: bool
    next_fire_at: datetime | None
    created_at: datetime
    updated_at: datetime
