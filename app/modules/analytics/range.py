"""Analytics view → date-range + bucketing resolution (pure, testable).

A "view" (daily / weekly / monthly / custom) maps to:
- an inclusive `[start, end]` date range (with sensible defaults if the caller
  doesn't supply explicit dates), and
- a `date_trunc` unit ("day" / "week" / "month") used to bucket the series.

Week buckets start on Monday to match PostgreSQL `date_trunc('week', ...)`.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from enum import StrEnum

from app.shared.exceptions import ValidationError


class AnalyticsView(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class ResolvedRange:
    start: date
    end: date
    unit: str  # day | week | month
    view: AnalyticsView

    def to_utc_datetime_range(self) -> tuple[datetime, datetime]:
        lo = datetime.combine(self.start, datetime.min.time(), tzinfo=timezone.utc)
        hi = datetime.combine(
            self.end + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc
        )
        return lo, hi


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _shift_months(d: date, months: int) -> date:
    total = (d.year * 12 + (d.month - 1)) + months
    year, month = divmod(total, 12)
    return date(year, month + 1, 1)


def _auto_unit(span_days: int) -> str:
    if span_days <= 45:
        return "day"
    if span_days <= 365:
        return "week"
    return "month"


def resolve_range(
    view: AnalyticsView,
    *,
    start: date | None,
    end: date | None,
    today: date,
) -> ResolvedRange:
    """Resolve the effective range + bucket unit for a view.

    Explicit `start`/`end` override the defaults for daily/weekly/monthly.
    `custom` requires both.
    """
    if view is AnalyticsView.CUSTOM:
        if start is None or end is None:
            raise ValidationError("A custom view requires both start and end dates.")
        if end < start:
            raise ValidationError("end must not be before start.")
        return ResolvedRange(start, end, _auto_unit((end - start).days), view)

    if start is not None and end is not None:
        if end < start:
            raise ValidationError("end must not be before start.")
        unit = {
            AnalyticsView.DAILY: "day",
            AnalyticsView.WEEKLY: "week",
            AnalyticsView.MONTHLY: "month",
        }[view]
        return ResolvedRange(start, end, unit, view)

    # Defaults anchored at `today`.
    if view is AnalyticsView.DAILY:
        return ResolvedRange(today - timedelta(days=29), today, "day", view)
    if view is AnalyticsView.WEEKLY:
        monday = today - timedelta(days=today.weekday())
        return ResolvedRange(monday - timedelta(weeks=11), today, "week", view)
    # MONTHLY
    return ResolvedRange(_shift_months(_month_start(today), -11), today, "month", view)


def enumerate_buckets(unit: str, start: date, end: date) -> list[date]:
    """All bucket-start dates from `start` to `end` inclusive for the unit."""
    if unit == "day":
        days = (end - start).days
        return [start + timedelta(days=i) for i in range(days + 1)]

    if unit == "week":
        cursor = start - timedelta(days=start.weekday())  # Monday on/before start
        out: list[date] = []
        while cursor <= end:
            out.append(cursor)
            cursor += timedelta(weeks=1)
        return out

    # month
    cursor = _month_start(start)
    out = []
    while cursor <= end:
        out.append(cursor)
        last = calendar.monthrange(cursor.year, cursor.month)[1]
        cursor = cursor + timedelta(days=last - cursor.day + 1)
    return out
