"""templates, categories, trackers + field_type enum

Revision ID: 20260601_0002
Revises: 20260601_0001
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260601_0002"
down_revision: str | Sequence[str] | None = "20260601_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


FIELD_TYPE_VALUES = (
    "number",
    "text",
    "boolean",
    "scale",
    "single_choice",
    "multi_choice",
    "duration",
    "date",
    "time",
)


def upgrade() -> None:
    # ── field_type enum ──────────────────────────────────────────────────────
    field_type = postgresql.ENUM(*FIELD_TYPE_VALUES, name="field_type")
    field_type.create(op.get_bind(), checkfirst=True)

    # ── template_categories ──────────────────────────────────────────────────
    op.create_table(
        "template_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("icon", sa.String(length=50), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_template_categories"),
        sa.UniqueConstraint("name", name="uq_template_categories_name"),
    )
    op.create_index(
        "ix_template_categories_name", "template_categories", ["name"]
    )

    # ── tracker_templates ────────────────────────────────────────────────────
    op.create_table(
        "tracker_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon", sa.String(length=50), nullable=True),
        sa.Column("color", sa.String(length=20), nullable=True),
        sa.Column(
            "is_public",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tracker_templates"),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["template_categories.id"],
            name="fk_tracker_templates_category_id_template_categories",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_tracker_templates_category_id", "tracker_templates", ["category_id"]
    )
    op.create_index("ix_tracker_templates_name", "tracker_templates", ["name"])
    op.create_index(
        "ix_tracker_templates_is_public", "tracker_templates", ["is_public"]
    )

    # ── tracker_template_fields ──────────────────────────────────────────────
    op.create_table(
        "tracker_template_fields",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_name", sa.String(length=100), nullable=False),
        sa.Column(
            "field_type",
            postgresql.ENUM(*FIELD_TYPE_VALUES, name="field_type", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "options_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "display_order",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tracker_template_fields"),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["tracker_templates.id"],
            name="fk_tracker_template_fields_template_id_tracker_templates",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_tracker_template_fields_template_id",
        "tracker_template_fields",
        ["template_id"],
    )

    # ── trackers ─────────────────────────────────────────────────────────────
    op.create_table(
        "trackers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "source_template_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon", sa.String(length=50), nullable=True),
        sa.Column("color", sa.String(length=20), nullable=True),
        sa.Column(
            "is_favorite",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_archived",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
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
        sa.PrimaryKeyConstraint("id", name="pk_trackers"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_trackers_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["template_categories.id"],
            name="fk_trackers_category_id_template_categories",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_template_id"],
            ["tracker_templates.id"],
            name="fk_trackers_source_template_id_tracker_templates",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_trackers_user_id", "trackers", ["user_id"])
    op.create_index("ix_trackers_category_id", "trackers", ["category_id"])
    op.create_index(
        "ix_trackers_source_template_id", "trackers", ["source_template_id"]
    )

    # ── tracker_fields ───────────────────────────────────────────────────────
    op.create_table(
        "tracker_fields",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracker_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_name", sa.String(length=100), nullable=False),
        sa.Column(
            "field_type",
            postgresql.ENUM(*FIELD_TYPE_VALUES, name="field_type", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "options_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "display_order",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tracker_fields"),
        sa.ForeignKeyConstraint(
            ["tracker_id"],
            ["trackers.id"],
            name="fk_tracker_fields_tracker_id_trackers",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_tracker_fields_tracker_id", "tracker_fields", ["tracker_id"])


def downgrade() -> None:
    op.drop_index("ix_tracker_fields_tracker_id", table_name="tracker_fields")
    op.drop_table("tracker_fields")

    op.drop_index("ix_trackers_source_template_id", table_name="trackers")
    op.drop_index("ix_trackers_category_id", table_name="trackers")
    op.drop_index("ix_trackers_user_id", table_name="trackers")
    op.drop_table("trackers")

    op.drop_index(
        "ix_tracker_template_fields_template_id", table_name="tracker_template_fields"
    )
    op.drop_table("tracker_template_fields")

    op.drop_index("ix_tracker_templates_is_public", table_name="tracker_templates")
    op.drop_index("ix_tracker_templates_name", table_name="tracker_templates")
    op.drop_index("ix_tracker_templates_category_id", table_name="tracker_templates")
    op.drop_table("tracker_templates")

    op.drop_index("ix_template_categories_name", table_name="template_categories")
    op.drop_table("template_categories")

    postgresql.ENUM(name="field_type").drop(op.get_bind(), checkfirst=True)
