"""Unit tests for the analytics range resolver (pure)."""

from __future__ import annotations

from datetime import date

import pytest

from app.modules.analytics.range import (
    AnalyticsView,
    enumerate_buckets,
    resolve_range,
)
from app.shared.exceptions import ValidationError


def test_daily_default_last_30_days() -> None:
    rr = resolve_range(
        AnalyticsView.DAILY, start=None, end=None, today=date(2026, 6, 3)
    )
    assert rr.unit == "day"
    assert rr.start == date(2026, 5, 5)
    assert rr.end == date(2026, 6, 3)


def test_weekly_default_aligns_to_monday() -> None:
    rr = resolve_range(
        AnalyticsView.WEEKLY, start=None, end=None, today=date(2026, 6, 3)
    )
    assert rr.unit == "week"
    # 2026-06-03 is a Wednesday → its Monday is 2026-06-01
    assert rr.start == date(2026, 6, 1) - __import__("datetime").timedelta(weeks=11)


def test_monthly_default_last_12_months() -> None:
    rr = resolve_range(
        AnalyticsView.MONTHLY, start=None, end=None, today=date(2026, 6, 3)
    )
    assert rr.unit == "month"
    assert rr.start == date(2025, 7, 1)


def test_custom_requires_dates() -> None:
    with pytest.raises(ValidationError):
        resolve_range(AnalyticsView.CUSTOM, start=None, end=None, today=date(2026, 6, 3))


def test_custom_auto_unit() -> None:
    rr = resolve_range(
        AnalyticsView.CUSTOM,
        start=date(2026, 1, 1),
        end=date(2026, 1, 20),
        today=date(2026, 6, 3),
    )
    assert rr.unit == "day"  # 19-day span


def test_enumerate_day_buckets() -> None:
    buckets = enumerate_buckets("day", date(2026, 6, 1), date(2026, 6, 3))
    assert buckets == [date(2026, 6, 1), date(2026, 6, 2), date(2026, 6, 3)]


def test_enumerate_month_buckets() -> None:
    buckets = enumerate_buckets("month", date(2026, 1, 15), date(2026, 3, 2))
    assert buckets == [date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1)]
