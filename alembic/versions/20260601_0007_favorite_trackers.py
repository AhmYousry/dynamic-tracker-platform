"""favorite_trackers table

Revision ID: 20260601_0007
Revises: 20260601_0006
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260601_0007"
down_revision: str | Sequence[str] | None = "20260601_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "favorite_trackers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracker_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_favorite_trackers"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_favorite_trackers_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tracker_id"],
            ["trackers.id"],
            name="fk_favorite_trackers_tracker_id_trackers",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "user_id", "tracker_id", name="uq_favorite_trackers_user_tracker"
        ),
    )
    op.create_index("ix_favorite_trackers_user_id", "favorite_trackers", ["user_id"])
    op.create_index(
        "ix_favorite_trackers_tracker_id", "favorite_trackers", ["tracker_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_favorite_trackers_tracker_id", table_name="favorite_trackers")
    op.drop_index("ix_favorite_trackers_user_id", table_name="favorite_trackers")
    op.drop_table("favorite_trackers")
