"""user profile columns + user_preferences table

Revision ID: 20260601_0010
Revises: 20260601_0009
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260601_0010"
down_revision: str | Sequence[str] | None = "20260601_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

THEME_VALUES = ("light", "dark", "system")


def upgrade() -> None:
    # ── users: profile columns ───────────────────────────────────────────────
    op.add_column("users", sa.Column("display_name", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("avatar_url", sa.String(length=1024), nullable=True))
    op.add_column("users", sa.Column("bio", sa.String(length=500), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default="UTC",
        ),
    )

    # ── theme_type enum ──────────────────────────────────────────────────────
    theme = postgresql.ENUM(*THEME_VALUES, name="theme_type")
    theme.create(op.get_bind(), checkfirst=True)

    # ── user_preferences ─────────────────────────────────────────────────────
    op.create_table(
        "user_preferences",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "theme",
            postgresql.ENUM(*THEME_VALUES, name="theme_type", create_type=False),
            nullable=False,
            server_default="system",
        ),
        sa.Column("language", sa.String(length=10), nullable=False, server_default="en"),
        sa.Column("week_start", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "date_format", sa.String(length=32), nullable=False, server_default="YYYY-MM-DD"
        ),
        sa.Column("time_format", sa.String(length=8), nullable=False, server_default="24h"),
        sa.Column("notify_email", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("notify_push", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "notify_reminders", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "notify_goal_updates", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "notify_streak_milestones",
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
        sa.PrimaryKeyConstraint("id", name="pk_user_preferences"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_preferences_user_id_users",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("user_id", name="uq_user_preferences_user_id"),
    )
    op.create_index("ix_user_preferences_user_id", "user_preferences", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_user_preferences_user_id", table_name="user_preferences")
    op.drop_table("user_preferences")
    postgresql.ENUM(name="theme_type").drop(op.get_bind(), checkfirst=True)

    op.drop_column("users", "timezone")
    op.drop_column("users", "bio")
    op.drop_column("users", "avatar_url")
    op.drop_column("users", "display_name")
