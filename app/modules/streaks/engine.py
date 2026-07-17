"""Pure streak math — no DB, no ORM, fully unit-testable.

A streak counts consecutive calendar days that have at least one entry.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True, slots=True)
class StreakResult:
    current_streak: int  # run ending at last_entry_date
    longest_streak: int
    last_entry_date: date | None


def compute_streaks(distinct_dates: list[date]) -> StreakResult:
    """Compute streak stats from a list of distinct entry dates.

    `distinct_dates` need not be sorted; duplicates are tolerated.
    """
    if not distinct_dates:
        return StreakResult(0, 0, None)

    dates = sorted(set(distinct_dates))
    longest = 1
    run = 1
    for prev, curr in zip(dates, dates[1:]):
        if curr == prev + timedelta(days=1):
            run += 1
        else:
            run = 1
        longest = max(longest, run)

    # After the loop, `run` is the length of the run ending at the latest date.
    return StreakResult(current_streak=run, longest_streak=longest, last_entry_date=dates[-1])


def effective_current_streak(
    *, current_streak: int, last_entry_date: date | None, today: date
) -> int:
    """The current streak as of `today`.

    A streak stays "alive" if the most recent entry was today or yesterday;
    once a full day is skipped it reads as 0 (even though the stored
    `current_streak` still records the historical run length).
    """
    if last_entry_date is None:
        return 0
    if last_entry_date == today or last_entry_date == today - timedelta(days=1):
        return current_streak
    return 0
