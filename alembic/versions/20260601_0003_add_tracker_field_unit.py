"""add unit column to tracker_fields

Revision ID: 20260601_0003
Revises: 20260601_0002
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260601_0003"
down_revision: str | Sequence[str] | None = "20260601_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tracker_fields",
        sa.Column("unit", sa.String(length=20), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tracker_fields", "unit")
