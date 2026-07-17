"""Pure scheduling math — computes the next fire time for a reminder.

No DB, no ORM: fully unit-testable. All datetimes are timezone-aware UTC.

Monthly reminders clamp `day_of_month` to the length of the target month, so a
"31st" reminder fires on the 28th/29th/30th in shorter months rather than
skipping them.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, time, timedelta, timezone

from app.modules.reminders.models import ReminderRepeat


def _at(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=timezone.utc)


def _month_day(year: int, month: int, day_of_month: int, t: time) -> datetime:
    last = calendar.monthrange(year, month)[1]
    return _at(date(year, month, min(day_of_month, last)), t)


def compute_next_fire(
    *,
    now: datetime,
    reminder_time: time,
    repeat: ReminderRepeat,
    day_of_week: int | None,
    day_of_month: int | None,
) -> datetime:
    """Return the next UTC datetime the reminder should fire, strictly after `now`.

    `now` must be timezone-aware UTC. `day_of_week`/`day_of_month` are required
    for weekly/monthly respectively (validated upstream).
    """
    if repeat is ReminderRepeat.DAILY:
        candidate = _at(now.date(), reminder_time)
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate

    if repeat is ReminderRepeat.WEEKLY:
        assert day_of_week is not None
        days_ahead = (day_of_week - now.weekday()) % 7
        candidate = _at(now.date() + timedelta(days=days_ahead), reminder_time)
        if candidate <= now:  # target weekday is today but the time has passed
            candidate += timedelta(days=7)
        return candidate

    # MONTHLY
    assert day_of_month is not None
    candidate = _month_day(now.year, now.month, day_of_month, reminder_time)
    if candidate <= now:
        year = now.year + (1 if now.month == 12 else 0)
        month = 1 if now.month == 12 else now.month + 1
        candidate = _month_day(year, month, day_of_month, reminder_time)
    return candidate
