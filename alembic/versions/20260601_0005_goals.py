"""goals table + goal enums

Revision ID: 20260601_0005
Revises: 20260601_0004
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260601_0005"
down_revision: str | Sequence[str] | None = "20260601_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERIOD_VALUES = ("daily", "weekly", "monthly", "custom")
AGG_VALUES = ("count", "sum", "average", "min", "max")


def upgrade() -> None:
    period = postgresql.ENUM(*PERIOD_VALUES, name="goal_period_type")
    aggregation = postgresql.ENUM(*AGG_VALUES, name="goal_aggregation")
    period.create(op.get_bind(), checkfirst=True)
    aggregation.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "goals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracker_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "aggregation",
            postgresql.ENUM(*AGG_VALUES, name="goal_aggregation", create_type=False),
            nullable=False,
        ),
        sa.Column("target_value", sa.Numeric(), nullable=False),
        sa.Column(
            "target_type",
            postgresql.ENUM(*PERIOD_VALUES, name="goal_period_type", create_type=False),
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_goals"),
        sa.ForeignKeyConstraint(
            ["tracker_id"],
            ["trackers.id"],
            name="fk_goals_tracker_id_trackers",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["field_id"],
            ["tracker_fields.id"],
            name="fk_goals_field_id_tracker_fields",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_goals_tracker_id", "goals", ["tracker_id"])
    op.create_index("ix_goals_field_id", "goals", ["field_id"])


def downgrade() -> None:
    op.drop_index("ix_goals_field_id", table_name="goals")
    op.drop_index("ix_goals_tracker_id", table_name="goals")
    op.drop_table("goals")

    postgresql.ENUM(name="goal_aggregation").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="goal_period_type").drop(op.get_bind(), checkfirst=True)
