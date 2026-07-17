"""Reminder ORM model + repeat-type enum.

A reminder optionally targets a tracker and fires at `reminder_time` on a
daily / weekly / monthly cadence. `next_fire_at` is a denormalized scheduling
anchor (UTC) the dispatch worker polls; it is recomputed whenever the schedule
changes or after the reminder fires.
"""

from __future__ import annotations

import uuid
from datetime import datetime, time
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    SmallInteger,
    String,
    Time,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ReminderRepeat(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class Reminder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "reminders"

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Optional tracker association — null = a general (non-tracker) reminder.
    tracker_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trackers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(String(150), nullable=False)
    reminder_time: Mapped[time] = mapped_column(Time, nullable=False)
    repeat_type: Mapped[ReminderRepeat] = mapped_column(
        Enum(
            ReminderRepeat,
            name="reminder_repeat_type",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )

    # 0=Monday … 6=Sunday — required for weekly, NULL otherwise.
    day_of_week: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    # 1–31 — required for monthly, NULL otherwise. Clamped to month length at
    # fire-time (e.g. 31 → 28/29/30 where needed).
    day_of_month: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    # Next scheduled fire (UTC). NULL when disabled / unschedulable.
    next_fire_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    def __repr__(self) -> str:
        return f"<Reminder id={self.id} title={self.title!r} repeat={self.repeat_type}>"
