"""Pydantic schemas for templates and their fields."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.database.enums import FieldType
from app.shared.schemas import APIModel


# ── Template fields ─────────────────────────────────────────────────────────


class TemplateFieldInput(APIModel):
    """Field payload as it appears inside template create/update requests."""

    field_name: str = Field(..., min_length=1, max_length=100)
    field_type: FieldType
    required: bool = False
    options_json: dict = Field(default_factory=dict)
    display_order: int = Field(0, ge=0)


class TemplateFieldOut(APIModel):
    id: uuid.UUID
    field_name: str
    field_type: FieldType
    required: bool
    options_json: dict
    display_order: int


# ── Templates ───────────────────────────────────────────────────────────────


class TemplateCreate(APIModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    icon: str | None = Field(None, max_length=50)
    color: str | None = Field(None, max_length=20)
    category_id: uuid.UUID | None = None
    is_public: bool = False
    fields: list[TemplateFieldInput] = Field(default_factory=list)


class TemplateUpdate(APIModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    icon: str | None = Field(None, max_length=50)
    color: str | None = Field(None, max_length=20)
    category_id: uuid.UUID | None = None
    is_public: bool | None = None
    # If provided, the field set is *replaced* in full. Omit to leave fields
    # untouched. An explicit empty list clears all fields.
    fields: list[TemplateFieldInput] | None = None


class TemplateOut(APIModel):
    id: uuid.UUID
    category_id: uuid.UUID | None
    name: str
    description: str | None
    icon: str | None
    color: str | None
    is_public: bool
    created_at: datetime
    fields: list[TemplateFieldOut]


# ── Clone ───────────────────────────────────────────────────────────────────


class ClonedTrackerOut(APIModel):
    """Response from the clone endpoint — the newly created tracker."""

    id: uuid.UUID
    user_id: uuid.UUID
    source_template_id: uuid.UUID | None
    category_id: uuid.UUID | None
    name: str
    description: str | None
    icon: str | None
    color: str | None
    is_favorite: bool
    is_archived: bool
    created_at: datetime
    field_count: int
