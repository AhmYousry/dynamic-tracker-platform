"""Entry ORM models.

`tracker_entries` is one logged record for a tracker. `tracker_entry_values`
holds the actual field values using a typed-column EAV layout: every row
references a `tracker_fields` definition and populates exactly one of the
`value_*` columns according to that field's type. This keeps values strongly
typed in the database (good for analytics) while staying schemaless at the
tracker level.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    Text,
    Time,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, UUIDPrimaryKeyMixin


class TrackerEntry(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tracker_entries"

    tracker_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trackers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    values: Mapped[list["TrackerEntryValue"]] = relationship(
        back_populates="entry",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<TrackerEntry id={self.id} tracker_id={self.tracker_id}>"


class TrackerEntryValue(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tracker_entry_values"

    entry_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tracker_entries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # CASCADE: when a tracker's fields are replaced (the trackers module does
    # replace-all on update), the removed field rows are deleted and their
    # historical entry values go with them.
    field_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tracker_fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Exactly one of these is populated, chosen by the field's type.
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_number: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    value_boolean: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    value_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    value_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    entry: Mapped[TrackerEntry] = relationship(back_populates="values")
