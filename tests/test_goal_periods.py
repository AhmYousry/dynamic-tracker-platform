"""Unit tests for goal period math — pure, no DB required."""

from __future__ import annotations

from datetime import date

from app.modules.goals.models import GoalPeriod
from app.modules.goals.periods import (
    clamp,
    enumerate_windows,
    period_window,
)


def test_daily_window_is_single_day() -> None:
    win = period_window(
        GoalPeriod.DAILY, date(2026, 6, 1), goal_start=date(2026, 1, 1), goal_end=None
    )
    assert win.start == win.end == date(2026, 6, 1)


def test_weekly_window_starts_monday() -> None:
    # 2026-06-03 is a Wednesday
    win = period_window(
        GoalPeriod.WEEKLY, date(2026, 6, 3), goal_start=date(2026, 1, 1), goal_end=None
    )
    assert win.start == date(2026, 6, 1)  # Monday
    assert win.end == date(2026, 6, 7)  # Sunday


def test_monthly_window_spans_calendar_month() -> None:
    win = period_window(
        GoalPeriod.MONTHLY, date(2026, 2, 15), goal_start=date(2026, 1, 1), goal_end=None
    )
    assert win.start == date(2026, 2, 1)
    assert win.end == date(2026, 2, 28)  # 2026 is not a leap year


def test_custom_window_is_goal_span() -> None:
    win = period_window(
        GoalPeriod.CUSTOM,
        date(2026, 6, 3),
        goal_start=date(2026, 6, 1),
        goal_end=date(2026, 6, 30),
    )
    assert win.start == date(2026, 6, 1)
    assert win.end == date(2026, 6, 30)


def test_enumerate_daily_windows_count() -> None:
    windows = enumerate_windows(
        GoalPeriod.DAILY, goal_start=date(2026, 6, 1), effective_end=date(2026, 6, 7)
    )
    assert len(windows) == 7


def test_enumerate_returns_empty_before_start() -> None:
    windows = enumerate_windows(
        GoalPeriod.DAILY, goal_start=date(2026, 6, 10), effective_end=date(2026, 6, 1)
    )
    assert windows == []


def test_clamp() -> None:
    assert clamp(date(2026, 1, 1), date(2026, 6, 1), date(2026, 6, 30)) == date(2026, 6, 1)
    assert clamp(date(2026, 12, 1), date(2026, 6, 1), date(2026, 6, 30)) == date(2026, 6, 30)
    assert clamp(date(2026, 6, 15), date(2026, 6, 1), date(2026, 6, 30)) == date(2026, 6, 15)
