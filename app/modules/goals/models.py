"""Goal ORM model + goal-specific enums.

A goal attaches to a tracker and measures progress toward `target_value` over a
recurring or custom period. `field_id` + `aggregation` decide *what* is
measured:
- aggregation=count, field_id=NULL  → number of entries logged in the period.
- aggregation=count, field_id=set   → number of values recorded for that field.
- aggregation=sum/average/min/max   → that statistic of the field's numeric
  values in the period (field_id required, must be numeric).
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class GoalPeriod(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class GoalAggregation(StrEnum):
    COUNT = "count"
    SUM = "sum"
    AVERAGE = "average"
    MIN = "min"
    MAX = "max"


def _enum_column(enum_cls: type[StrEnum], name: str) -> Mapped:
    return mapped_column(
        Enum(
            enum_cls,
            name=name,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )


class Goal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "goals"

    tracker_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trackers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Optional: which field to measure. NULL only valid with aggregation=count.
    field_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tracker_fields.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    aggregation: Mapped[GoalAggregation] = _enum_column(
        GoalAggregation, "goal_aggregation"
    )
    target_value: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    target_type: Mapped[GoalPeriod] = _enum_column(GoalPeriod, "goal_period_type")

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    def __repr__(self) -> str:
        return f"<Goal id={self.id} tracker_id={self.tracker_id} type={self.target_type}>"
