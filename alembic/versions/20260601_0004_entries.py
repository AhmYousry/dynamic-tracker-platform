"""tracker_entries and tracker_entry_values

Revision ID: 20260601_0004
Revises: 20260601_0003
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260601_0004"
down_revision: str | Sequence[str] | None = "20260601_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tracker_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracker_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tracker_entries"),
        sa.ForeignKeyConstraint(
            ["tracker_id"],
            ["trackers.id"],
            name="fk_tracker_entries_tracker_id_trackers",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_tracker_entries_user_id_users",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_tracker_entries_tracker_id", "tracker_entries", ["tracker_id"])
    op.create_index("ix_tracker_entries_user_id", "tracker_entries", ["user_id"])
    op.create_index("ix_tracker_entries_created_at", "tracker_entries", ["created_at"])

    op.create_table(
        "tracker_entry_values",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entry_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("value_number", sa.Numeric(), nullable=True),
        sa.Column("value_boolean", sa.Boolean(), nullable=True),
        sa.Column("value_date", sa.Date(), nullable=True),
        sa.Column("value_time", sa.Time(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_tracker_entry_values"),
        sa.ForeignKeyConstraint(
            ["entry_id"],
            ["tracker_entries.id"],
            name="fk_tracker_entry_values_entry_id_tracker_entries",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["field_id"],
            ["tracker_fields.id"],
            name="fk_tracker_entry_values_field_id_tracker_fields",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_tracker_entry_values_entry_id", "tracker_entry_values", ["entry_id"]
    )
    op.create_index(
        "ix_tracker_entry_values_field_id", "tracker_entry_values", ["field_id"]
    )


def downgrade() -> None:
    op.drop_index(
        "ix_tracker_entry_values_field_id", table_name="tracker_entry_values"
    )
    op.drop_index(
        "ix_tracker_entry_values_entry_id", table_name="tracker_entry_values"
    )
    op.drop_table("tracker_entry_values")

    op.drop_index("ix_tracker_entries_created_at", table_name="tracker_entries")
    op.drop_index("ix_tracker_entries_user_id", table_name="tracker_entries")
    op.drop_index("ix_tracker_entries_tracker_id", table_name="tracker_entries")
    op.drop_table("tracker_entries")
