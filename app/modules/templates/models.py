"""Tracker-template ORM models.

Schema follows the spec strictly: `tracker_templates` keeps only `created_at`
(no `updated_at`), and `tracker_template_fields` has no timestamps.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, UUIDPrimaryKeyMixin
from app.database.enums import FieldType


class TrackerTemplate(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tracker_templates"

    category_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("template_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_public: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    fields: Mapped[list["TrackerTemplateField"]] = relationship(
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="TrackerTemplateField.display_order",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<TrackerTemplate id={self.id} name={self.name!r}>"


class TrackerTemplateField(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tracker_template_fields"

    template_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tracker_templates.id", ondelete="CASCADE"),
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
    options_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    template: Mapped[TrackerTemplate] = relationship(back_populates="fields")
