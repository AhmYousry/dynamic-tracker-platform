"""tracker_streaks table

Revision ID: 20260601_0009
Revises: 20260601_0008
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260601_0009"
down_revision: str | Sequence[str] | None = "20260601_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tracker_streaks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracker_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("current_streak", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("longest_streak", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("last_entry_date", sa.Date(), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_tracker_streaks"),
        sa.ForeignKeyConstraint(
            ["tracker_id"],
            ["trackers.id"],
            name="fk_tracker_streaks_tracker_id_trackers",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("tracker_id", name="uq_tracker_streaks_tracker"),
    )
    op.create_index("ix_tracker_streaks_tracker_id", "tracker_streaks", ["tracker_id"])


def downgrade() -> None:
    op.drop_index("ix_tracker_streaks_tracker_id", table_name="tracker_streaks")
    op.drop_table("tracker_streaks")
