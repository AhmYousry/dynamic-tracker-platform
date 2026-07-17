"""Pure date math for goal periods — no DB, no ORM, fully unit-testable.

Week boundaries use Monday as the first day to match PostgreSQL's
`date_trunc('week', ...)`, so the buckets produced here line up exactly with
the SQL aggregation buckets in the repository.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from app.modules.goals.models import GoalPeriod


@dataclass(frozen=True, slots=True)
class Window:
    """An inclusive date span [start, end]."""

    start: date
    end: date

    def to_utc_datetime_range(self) -> tuple[datetime, datetime]:
        """Half-open UTC datetime range [start 00:00, end+1day 00:00).

        Entry timestamps are tz-aware UTC; comparing against this range buckets
        an entry into the calendar day/week/month it was created in (UTC).
        """
        lo = datetime.combine(self.start, datetime.min.time(), tzinfo=timezone.utc)
        hi = datetime.combine(
            self.end + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc
        )
        return lo, hi


def date_trunc_unit(period: GoalPeriod) -> str:
    """Map a goal period onto the PostgreSQL `date_trunc` unit."""
    return {
        GoalPeriod.DAILY: "day",
        GoalPeriod.WEEKLY: "week",
        GoalPeriod.MONTHLY: "month",
    }[period]


def _month_window(ref: date) -> Window:
    start = ref.replace(day=1)
    last_day = calendar.monthrange(ref.year, ref.month)[1]
    return Window(start, ref.replace(day=last_day))


def _week_window(ref: date) -> Window:
    start = ref - timedelta(days=ref.weekday())  # Monday
    return Window(start, start + timedelta(days=6))


def period_window(
    period: GoalPeriod,
    ref: date,
    *,
    goal_start: date,
    goal_end: date | None,
) -> Window:
    """The period window containing `ref`.

    For CUSTOM goals the single window is `[goal_start, goal_end]`.
    """
    if period is GoalPeriod.CUSTOM:
        return Window(goal_start, goal_end or ref)
    if period is GoalPeriod.DAILY:
        return Window(ref, ref)
    if period is GoalPeriod.WEEKLY:
        return _week_window(ref)
    return _month_window(ref)


def clamp(value: date, low: date, high: date | None) -> date:
    if value < low:
        return low
    if high is not None and value > high:
        return high
    return value


def enumerate_windows(
    period: GoalPeriod,
    *,
    goal_start: date,
    effective_end: date,
) -> list[Window]:
    """Every period window from `goal_start` through `effective_end` (inclusive).

    CUSTOM yields a single window. Returns an empty list if the goal hasn't
    started yet (goal_start > effective_end).
    """
    if goal_start > effective_end:
        return []

    if period is GoalPeriod.CUSTOM:
        return [Window(goal_start, effective_end)]

    windows: list[Window] = []
    cursor = goal_start
    guard = 0
    while cursor <= effective_end and guard < 10_000:
        guard += 1
        win = period_window(
            period, cursor, goal_start=goal_start, goal_end=None
        )
        windows.append(win)
        cursor = win.end + timedelta(days=1)
    return windows
