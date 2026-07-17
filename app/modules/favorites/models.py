"""Favorite-tracker ORM model.

A simple join between a user and a tracker. The unique constraint guarantees a
user can favorite a given tracker at most once. `trackers.is_favorite` is kept
in sync by the service as a denormalized convenience flag, but this table is
the source of truth.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, UUIDPrimaryKeyMixin


class FavoriteTracker(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "favorite_trackers"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "tracker_id", name="uq_favorite_trackers_user_tracker"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tracker_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trackers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    def __repr__(self) -> str:
        return f"<FavoriteTracker user_id={self.user_id} tracker_id={self.tracker_id}>"
