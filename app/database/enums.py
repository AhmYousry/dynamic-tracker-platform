"""Shared SQLAlchemy enums used across modules."""

from __future__ import annotations

from enum import StrEnum


class FieldType(StrEnum):
    """Type of a dynamic field on a template or tracker.

    Used by `tracker_template_fields.field_type` and `tracker_fields.field_type`.
    Persisted as the Postgres enum `field_type`.
    """

    NUMBER = "number"
    TEXT = "text"
    BOOLEAN = "boolean"
    SCALE = "scale"
    SINGLE_CHOICE = "single_choice"
    MULTI_CHOICE = "multi_choice"
    DURATION = "duration"
    DATE = "date"
    TIME = "time"
