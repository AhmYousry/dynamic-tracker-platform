"""Pydantic schemas for streaks and badges."""

from __future__ import annotations

import uuid
from datetime import date

from app.shared.schemas import APIModel


class StreakOut(APIModel):
    tracker_id: uuid.UUID
    # The stored historical run length ending at last_entry_date.
    current_streak: int
    # The current streak as of today (0 if the run was broken).
    active_streak: int
    longest_streak: int
    last_entry_date: date | None
    is_active: bool


class CurrentStreakOut(APIModel):
    tracker_id: uuid.UUID
    current_streak: int
    active_streak: int
    is_active: bool
    last_entry_date: date | None


class LongestStreakOut(APIModel):
    tracker_id: uuid.UUID
    longest_streak: int


class BadgeOut(APIModel):
    code: str
    label: str
    description: str
    earned: bool
