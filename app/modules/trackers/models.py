"""Tracker ORM models.

The full trackers module (CRUD, favorite, archive, search, etc.) is built in
its own phase. The models here are the durable schema — they don't change when
the rest of the module lands; only repos/services/routes get added.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.database.enums import FieldType


class Tracker(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "trackers"

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # If a category is deleted, the tracker stays — just becomes uncategorized.
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("template_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # If the source template is deleted the tracker stays — it's the user's
    # data, not the template's.
    source_template_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tracker_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str | None] = mapped_column(String(20), nullable=True)

    is_favorite: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    is_archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    fields: Mapped[list["TrackerField"]] = relationship(
        back_populates="tracker",
        cascade="all, delete-orphan",
        order_by="TrackerField.display_order",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Tracker id={self.id} name={self.name!r}>"


class TrackerField(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tracker_fields"

    tracker_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trackers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    field_type: Mapped[FieldType] = mapped_column(
        Enum(
            FieldType,
            name="field_type",
            values_callable=lambda enum: [m.value for m in enum],
        ),
        nullable=False,
    )
    required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # Optional unit of measure for the field (e.g. "kg", "ml", "minutes").
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    options_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    tracker: Mapped["Tracker"] = relationship(back_populates="fields")
