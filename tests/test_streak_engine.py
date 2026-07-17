"""Unit tests for the pure streak engine."""

from __future__ import annotations

from datetime import date

from app.modules.streaks.engine import (
    compute_streaks,
    effective_current_streak,
)


def test_empty() -> None:
    r = compute_streaks([])
    assert (r.current_streak, r.longest_streak, r.last_entry_date) == (0, 0, None)


def test_single_day() -> None:
    r = compute_streaks([date(2026, 6, 1)])
    assert r.current_streak == 1 and r.longest_streak == 1
    assert r.last_entry_date == date(2026, 6, 1)


def test_consecutive_run() -> None:
    r = compute_streaks([date(2026, 6, 1), date(2026, 6, 2), date(2026, 6, 3)])
    assert r.current_streak == 3 and r.longest_streak == 3


def test_gap_resets_current_keeps_longest() -> None:
    dates = [
        date(2026, 6, 1),
        date(2026, 6, 2),
        date(2026, 6, 3),  # longest run of 3
        date(2026, 6, 10),
        date(2026, 6, 11),  # current run of 2
    ]
    r = compute_streaks(dates)
    assert r.longest_streak == 3
    assert r.current_streak == 2
    assert r.last_entry_date == date(2026, 6, 11)


def test_duplicates_and_unsorted() -> None:
    dates = [date(2026, 6, 3), date(2026, 6, 1), date(2026, 6, 2), date(2026, 6, 2)]
    r = compute_streaks(dates)
    assert r.current_streak == 3 and r.longest_streak == 3


def test_effective_current_alive_today() -> None:
    assert (
        effective_current_streak(
            current_streak=5, last_entry_date=date(2026, 6, 2), today=date(2026, 6, 2)
        )
        == 5
    )


def test_effective_current_alive_yesterday() -> None:
    assert (
        effective_current_streak(
            current_streak=5, last_entry_date=date(2026, 6, 1), today=date(2026, 6, 2)
        )
        == 5
    )


def test_effective_current_broken() -> None:
    assert (
        effective_current_streak(
            current_streak=5, last_entry_date=date(2026, 5, 30), today=date(2026, 6, 2)
        )
        == 0
    )
