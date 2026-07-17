"""Reusable list-query helpers: sorting (and the building blocks for filtering).

Sorting is opt-in and safe: each resource declares an **allowlist** mapping
public sort keys to ORM columns, so clients can never sort by an arbitrary or
non-indexed column. The `sort` query string is `field` (ascending) or `-field`
(descending), and multiple keys may be comma-separated:

    ?sort=name              → name ASC
    ?sort=-created_at       → created_at DESC
    ?sort=-is_favorite,name → favorites first, then name A→Z

The resolved column is always paired with the primary key as a final tiebreaker
so pagination is stable across pages.
"""

from __future__ import annotations

from sqlalchemy import asc, desc
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.orm.attributes import InstrumentedAttribute

from app.shared.exceptions import ValidationError

# A resource's sortable surface: public key → ORM column.
SortAllowlist = dict[str, InstrumentedAttribute]


def parse_sort(
    sort: str | None,
    *,
    allowed: SortAllowlist,
    default: str,
    tiebreaker: InstrumentedAttribute | None = None,
) -> list[ColumnElement]:
    """Turn a `sort` query string into a list of ORM `order_by` clauses.

    Args:
        sort: the raw query value (e.g. "-created_at,name"); falls back to
            `default` when None/empty.
        allowed: mapping of accepted keys to columns.
        default: the default sort expression used when `sort` is omitted.
        tiebreaker: appended last for stable ordering (usually the PK).

    Raises:
        ValidationError: if any key is not in the allowlist (HTTP 422).
    """
    raw = (sort or default).strip()
    clauses: list[ColumnElement] = []

    for token in (t.strip() for t in raw.split(",") if t.strip()):
        descending = token.startswith("-")
        key = token[1:] if descending else token
        column = allowed.get(key)
        if column is None:
            raise ValidationError(
                f"Cannot sort by '{key}'.",
                details={"allowed": sorted(allowed)},
            )
        clauses.append(desc(column) if descending else asc(column))

    if tiebreaker is not None:
        clauses.append(asc(tiebreaker))
    return clauses
