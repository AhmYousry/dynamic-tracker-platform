"""Tracker-streak ORM model.

One row per tracker (enforced by a unique constraint). `current_streak` is the
length of the consecutive-day run ending at `last_entry_date`; `longest_streak`
is the all-time maximum. Whether the current streak is still "alive" relative
to today is computed at read time, not stored.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TrackerStreak(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tracker_streaks"
    __table_args__ = (
        UniqueConstraint("tracker_id", name="uq_tracker_streaks_tracker"),
    )

    tracker_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trackers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    current_streak: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    longest_streak: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    last_entry_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    def __repr__(self) -> str:
        return (
            f"<TrackerStreak tracker_id={self.tracker_id} "
            f"current={self.current_streak} longest={self.longest_streak}>"
        )
