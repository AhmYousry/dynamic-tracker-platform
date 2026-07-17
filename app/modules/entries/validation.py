"""Reusable entry-value validation engine.

Given a tracker's field definitions and a submitted `{field_id: value}` map,
this module validates and coerces every value according to its field's type,
then returns the database column-kwargs for each `tracker_entry_values` row.

Design goals:
- ORM-light: it reads field definitions through a small structural protocol
  (`FieldDef`), so it can be reused outside the entries module (imports, bulk
  edits, analytics back-fills).
- Fail-aggregating: every field is checked and *all* errors are reported at
  once, rather than bailing on the first one.
- Clear errors: each error names the field and explains the problem.
"""

from __future__ import annotations

import uuid
from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol, runtime_checkable

from app.database.enums import FieldType
from app.shared.exceptions import ValidationError


@runtime_checkable
class FieldDef(Protocol):
    """Structural type satisfied by `TrackerField`."""

    id: uuid.UUID
    field_name: str
    field_type: FieldType
    required: bool
    options_json: dict


# Field types the entry engine knows how to store, mapped to the value column.
_NUMERIC_TYPES = {FieldType.NUMBER, FieldType.SCALE, FieldType.DURATION}
_SELECT_TYPES = {FieldType.SINGLE_CHOICE}


class _FieldError(Exception):
    """Internal — raised by a single-field coercer, collected by the engine."""


def validate_entry_values(
    fields: list[FieldDef],
    submitted: dict[uuid.UUID, Any],
) -> dict[uuid.UUID, dict[str, Any]]:
    """Validate `submitted` against `fields`.

    Returns a mapping of `field_id -> column kwargs` (e.g.
    `{field_id: {"value_number": Decimal("5")}}`) for the values that should be
    persisted. Fields left blank (and not required) are simply omitted.

    Raises `ValidationError` with `details={"errors": [...]}` if anything is
    wrong — covering unknown fields, missing required values, and bad types.
    """
    fields_by_id = {f.id: f for f in fields}
    errors: list[dict[str, Any]] = []
    result: dict[uuid.UUID, dict[str, Any]] = {}

    # 1. Reject any submitted field that doesn't belong to this tracker.
    for field_id in submitted:
        if field_id not in fields_by_id:
            errors.append(
                {
                    "field_id": str(field_id),
                    "field_name": None,
                    "message": "Unknown field for this tracker.",
                }
            )

    # 2. Validate each defined field.
    for field in fields:
        raw = submitted.get(field.id)
        is_blank = raw is None or (isinstance(raw, str) and raw.strip() == "")

        if is_blank:
            if field.required:
                errors.append(
                    {
                        "field_id": str(field.id),
                        "field_name": field.field_name,
                        "message": "This field is required.",
                    }
                )
            continue

        try:
            result[field.id] = _coerce(field, raw)
        except _FieldError as exc:
            errors.append(
                {
                    "field_id": str(field.id),
                    "field_name": field.field_name,
                    "message": str(exc),
                }
            )

    if errors:
        raise ValidationError(
            "One or more entry values are invalid.",
            details={"errors": errors},
        )
    return result


def extract_value(field_type: FieldType, row: Any) -> Any:
    """Reconstruct the Python value from a persisted entry-value row.

    `row` is anything exposing the `value_*` attributes (the ORM object).
    """
    if field_type == FieldType.BOOLEAN:
        return row.value_boolean
    if field_type in _NUMERIC_TYPES:
        return float(row.value_number) if row.value_number is not None else None
    if field_type == FieldType.DATE:
        return row.value_date.isoformat() if row.value_date else None
    if field_type == FieldType.TIME:
        return row.value_time.isoformat() if row.value_time else None
    # text + single_choice both live in value_text
    return row.value_text


# ── Per-type coercion ────────────────────────────────────────────────────────


def _coerce(field: FieldDef, raw: Any) -> dict[str, Any]:
    ftype = field.field_type

    if ftype == FieldType.TEXT:
        return {"value_text": _as_text(raw)}
    if ftype in _NUMERIC_TYPES:
        return {"value_number": _as_number(raw)}
    if ftype == FieldType.BOOLEAN:
        return {"value_boolean": _as_bool(raw)}
    if ftype == FieldType.DATE:
        return {"value_date": _as_date(raw)}
    if ftype == FieldType.TIME:
        return {"value_time": _as_time(raw)}
    if ftype in _SELECT_TYPES:
        return {"value_text": _as_select(field, raw)}

    # multi_choice and any future type aren't representable in the current
    # value columns. Fail loudly rather than silently dropping data.
    raise _FieldError(
        f"Field type '{ftype.value}' is not supported for entries yet."
    )


def _as_text(raw: Any) -> str:
    if not isinstance(raw, str):
        raise _FieldError("Expected a string.")
    return raw


def _as_number(raw: Any) -> Decimal:
    if isinstance(raw, bool):  # bool is a subclass of int — reject explicitly
        raise _FieldError("Expected a number, got a boolean.")
    if isinstance(raw, (int, float)):
        return Decimal(str(raw))
    if isinstance(raw, str):
        try:
            return Decimal(raw.strip())
        except (InvalidOperation, ValueError):
            raise _FieldError("Expected a valid number.") from None
    raise _FieldError("Expected a number.")


def _as_bool(raw: Any) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int) and raw in (0, 1):
        return bool(raw)
    if isinstance(raw, str):
        lowered = raw.strip().lower()
        if lowered in ("true", "1", "yes"):
            return True
        if lowered in ("false", "0", "no"):
            return False
    raise _FieldError("Expected a boolean (true/false).")


def _as_date(raw: Any) -> date:
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        try:
            return date.fromisoformat(raw.strip())
        except ValueError:
            raise _FieldError("Expected an ISO date (YYYY-MM-DD).") from None
    raise _FieldError("Expected an ISO date (YYYY-MM-DD).")


def _as_time(raw: Any) -> time:
    if isinstance(raw, time):
        return raw
    if isinstance(raw, str):
        try:
            return time.fromisoformat(raw.strip())
        except ValueError:
            raise _FieldError("Expected an ISO time (HH:MM or HH:MM:SS).") from None
    raise _FieldError("Expected an ISO time (HH:MM or HH:MM:SS).")


def _as_select(field: FieldDef, raw: Any) -> str:
    if not isinstance(raw, str):
        raise _FieldError("Expected one of the allowed options (string).")
    options = field.options_json.get("options") if field.options_json else None
    if not isinstance(options, list) or not options:
        raise _FieldError("This select field has no configured options.")
    if raw not in options:
        raise _FieldError(f"Value must be one of: {', '.join(map(str, options))}.")
    return raw
