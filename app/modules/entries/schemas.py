"""Pydantic schemas for the entry system."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field, model_validator

from app.database.enums import FieldType
from app.shared.schemas import APIModel


class EntryValueInput(APIModel):
    field_id: uuid.UUID
    # The raw value — its concrete type depends on the field (str/number/bool).
    # Validation/coercion happens in the validation engine, not here.
    value: Any


class EntryCreate(APIModel):
    values: list[EntryValueInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def _no_duplicate_fields(self) -> "EntryCreate":
        _ensure_unique(self.values)
        return self


class EntryUpdate(APIModel):
    # Editing replaces the entry's full value set, then re-validates against the
    # tracker definition (same rules as create).
    values: list[EntryValueInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def _no_duplicate_fields(self) -> "EntryUpdate":
        _ensure_unique(self.values)
        return self


def _ensure_unique(values: list[EntryValueInput]) -> None:
    ids = [v.field_id for v in values]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate field_id in entry values.")


class EntryValueOut(APIModel):
    field_id: uuid.UUID
    field_name: str
    field_type: FieldType
    value: Any


class EntryOut(APIModel):
    id: uuid.UUID
    tracker_id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    values: list[EntryValueOut]
