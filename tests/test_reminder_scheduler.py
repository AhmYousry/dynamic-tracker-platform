"""Unit tests for the reminder scheduler — pure, no DB."""

from __future__ import annotations

from datetime import datetime, time, timezone

from app.modules.reminders.models import ReminderRepeat
from app.modules.reminders.scheduler import compute_next_fire


def _utc(y: int, m: int, d: int, hh: int, mm: int) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)


def test_daily_later_today() -> None:
    nxt = compute_next_fire(
        now=_utc(2026, 6, 1, 8, 0),
        reminder_time=time(20, 0),
        repeat=ReminderRepeat.DAILY,
        day_of_week=None,
        day_of_month=None,
    )
    assert nxt == _utc(2026, 6, 1, 20, 0)


def test_daily_rolls_to_tomorrow_when_passed() -> None:
    nxt = compute_next_fire(
        now=_utc(2026, 6, 1, 21, 0),
        reminder_time=time(20, 0),
        repeat=ReminderRepeat.DAILY,
        day_of_week=None,
        day_of_month=None,
    )
    assert nxt == _utc(2026, 6, 2, 20, 0)


def test_weekly_picks_next_matching_weekday() -> None:
    # 2026-06-01 is Monday (weekday 0). Target Friday (4).
    nxt = compute_next_fire(
        now=_utc(2026, 6, 1, 9, 0),
        reminder_time=time(9, 0),
        repeat=ReminderRepeat.WEEKLY,
        day_of_week=4,
        day_of_month=None,
    )
    assert nxt == _utc(2026, 6, 5, 9, 0)  # Friday


def test_weekly_same_day_time_passed_rolls_a_week() -> None:
    # Monday, target Monday, but time already passed → +7 days
    nxt = compute_next_fire(
        now=_utc(2026, 6, 1, 12, 0),
        reminder_time=time(9, 0),
        repeat=ReminderRepeat.WEEKLY,
        day_of_week=0,
        day_of_month=None,
    )
    assert nxt == _utc(2026, 6, 8, 9, 0)


def test_monthly_clamps_to_short_month() -> None:
    # day_of_month=31, but Feb 2026 has 28 days → fires on the 28th
    nxt = compute_next_fire(
        now=_utc(2026, 2, 15, 9, 0),
        reminder_time=time(9, 0),
        repeat=ReminderRepeat.MONTHLY,
        day_of_week=None,
        day_of_month=31,
    )
    assert nxt == _utc(2026, 2, 28, 9, 0)


def test_monthly_advances_year_from_december() -> None:
    nxt = compute_next_fire(
        now=_utc(2026, 12, 20, 9, 0),
        reminder_time=time(9, 0),
        repeat=ReminderRepeat.MONTHLY,
        day_of_week=None,
        day_of_month=10,
    )
    assert nxt == _utc(2027, 1, 10, 9, 0)
