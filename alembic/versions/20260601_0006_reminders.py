"""reminders table + repeat-type enum

Revision ID: 20260601_0006
Revises: 20260601_0005
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260601_0006"
down_revision: str | Sequence[str] | None = "20260601_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REPEAT_VALUES = ("daily", "weekly", "monthly")


def upgrade() -> None:
    repeat = postgresql.ENUM(*REPEAT_VALUES, name="reminder_repeat_type")
    repeat.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "reminders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracker_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("reminder_time", sa.Time(), nullable=False),
        sa.Column(
            "repeat_type",
            postgresql.ENUM(*REPEAT_VALUES, name="reminder_repeat_type", create_type=False),
            nullable=False,
        ),
        sa.Column("day_of_week", sa.SmallInteger(), nullable=True),
        sa.Column("day_of_month", sa.SmallInteger(), nullable=True),
        sa.Column(
            "enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("next_fire_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_reminders"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_reminders_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tracker_id"],
            ["trackers.id"],
            name="fk_reminders_tracker_id_trackers",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_reminders_user_id", "reminders", ["user_id"])
    op.create_index("ix_reminders_tracker_id", "reminders", ["tracker_id"])
    op.create_index("ix_reminders_next_fire_at", "reminders", ["next_fire_at"])


def downgrade() -> None:
    op.drop_index("ix_reminders_next_fire_at", table_name="reminders")
    op.drop_index("ix_reminders_tracker_id", table_name="reminders")
    op.drop_index("ix_reminders_user_id", table_name="reminders")
    op.drop_table("reminders")

    postgresql.ENUM(name="reminder_repeat_type").drop(op.get_bind(), checkfirst=True)
