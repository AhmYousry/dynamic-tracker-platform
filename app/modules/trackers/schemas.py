"""Pydantic schemas + validation for the custom tracker engine.

Field-type vocabulary for *custom* trackers is the 6-value set from the spec
(text, number, boolean, date, time, select). `select` is mapped onto the shared
`FieldType.SINGLE_CHOICE` on the way to the database — see `to_field_type()`.
Stored/returned values therefore use the canonical `FieldType` enum.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import Field, model_validator

from app.database.enums import FieldType
from app.shared.schemas import APIModel


class CustomFieldType(StrEnum):
    """The field types a user may pick when building a custom tracker."""

    TEXT = "text"
    NUMBER = "number"
    BOOLEAN = "boolean"
    DATE = "date"
    TIME = "time"
    SELECT = "select"

    def to_field_type(self) -> FieldType:
        """Map the API-facing type onto the persisted `FieldType`."""
        return _CUSTOM_TO_STORED[self]


_CUSTOM_TO_STORED: dict[CustomFieldType, FieldType] = {
    CustomFieldType.TEXT: FieldType.TEXT,
    CustomFieldType.NUMBER: FieldType.NUMBER,
    CustomFieldType.BOOLEAN: FieldType.BOOLEAN,
    CustomFieldType.DATE: FieldType.DATE,
    CustomFieldType.TIME: FieldType.TIME,
    CustomFieldType.SELECT: FieldType.SINGLE_CHOICE,
}


# ── Field input ──────────────────────────────────────────────────────────────


class TrackerFieldInput(APIModel):
    field_name: str = Field(..., min_length=1, max_length=100)
    field_type: CustomFieldType
    required: bool = False
    unit: str | None = Field(None, max_length=20)
    options_json: dict = Field(default_factory=dict)
    display_order: int | None = Field(
        None, ge=0, description="Auto-assigned by position if omitted"
    )

    @model_validator(mode="after")
    def _validate_per_type(self) -> "TrackerFieldInput":
        if self.field_type is CustomFieldType.SELECT:
            options = self.options_json.get("options")
            if not isinstance(options, list) or not options:
                raise ValueError(
                    "A 'select' field requires options_json.options to be a "
                    "non-empty list."
                )
            if not all(isinstance(o, str) and o.strip() for o in options):
                raise ValueError("All select options must be non-empty strings.")
            if len(set(options)) != len(options):
                raise ValueError("Select options must be unique.")
        else:
            # A unit on a boolean/select field is meaningless; reject early so
            # the data stays clean.
            if self.field_type in (CustomFieldType.BOOLEAN, CustomFieldType.SELECT):
                if self.unit is not None:
                    raise ValueError(
                        f"A '{self.field_type.value}' field cannot have a unit."
                    )
        return self


# ── Tracker create / update ──────────────────────────────────────────────────


class TrackerCreate(APIModel):
    name: str = Field(..., min_length=1, max_length=100)
    icon: str | None = Field(None, max_length=50)
    color: str | None = Field(None, max_length=20)
    template_id: uuid.UUID | None = Field(
        None, description="Optional source template reference (no field copy here)"
    )
    fields: list[TrackerFieldInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def _no_duplicate_field_names(self) -> "TrackerCreate":
        _ensure_unique_field_names(self.fields)
        return self


class TrackerUpdate(APIModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    icon: str | None = Field(None, max_length=50)
    color: str | None = Field(None, max_length=20)
    # If provided, the field set is replaced in full. Omit to leave untouched;
    # an explicit empty list clears all fields.
    fields: list[TrackerFieldInput] | None = None

    @model_validator(mode="after")
    def _no_duplicate_field_names(self) -> "TrackerUpdate":
        if self.fields is not None:
            _ensure_unique_field_names(self.fields)
        return self


def _ensure_unique_field_names(fields: list[TrackerFieldInput]) -> None:
    names = [f.field_name.strip().lower() for f in fields]
    if len(set(names)) != len(names):
        raise ValueError("Field names must be unique within a tracker.")


# ── Output ─────────────────────────────────────────────────────────────────


class TrackerFieldOut(APIModel):
    id: uuid.UUID
    field_name: str
    # Returned as the canonical stored FieldType (e.g. select -> single_choice).
    field_type: FieldType
    required: bool
    unit: str | None
    options_json: dict
    display_order: int


class TrackerOut(APIModel):
    id: uuid.UUID
    user_id: uuid.UUID
    source_template_id: uuid.UUID | None
    category_id: uuid.UUID | None
    name: str
    icon: str | None
    color: str | None
    is_favorite: bool
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    fields: list[TrackerFieldOut]


class TrackerSummary(APIModel):
    """Lightweight row for list/search results — omits the field definitions."""

    id: uuid.UUID
    name: str
    icon: str | None
    color: str | None
    is_favorite: bool
    is_archived: bool
    created_at: datetime
    updated_at: datetime
