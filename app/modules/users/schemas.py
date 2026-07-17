"""Pydantic schemas for user settings."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import EmailStr, Field, field_validator

from app.modules.users.models import Role, ThemeType
from app.shared.schemas import APIModel


def _validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"Unknown timezone '{value}'.") from exc
    return value


# ── Profile ──────────────────────────────────────────────────────────────────


class ProfileOut(APIModel):
    id: uuid.UUID
    email: EmailStr
    username: str
    display_name: str | None
    avatar_url: str | None
    bio: str | None
    timezone: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(APIModel):
    display_name: str | None = Field(None, max_length=100)
    avatar_url: str | None = Field(None, max_length=1024)
    bio: str | None = Field(None, max_length=500)
    timezone: str | None = Field(None, max_length=64)

    @field_validator("timezone")
    @classmethod
    def _tz(cls, value: str | None) -> str | None:
        return None if value is None else _validate_timezone(value)


# ── Credential changes (all require the current password) ────────────────────


class PasswordChange(APIModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class EmailChange(APIModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_email: EmailStr


class UsernameChange(APIModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )


# ── Theme ────────────────────────────────────────────────────────────────────


class ThemeOut(APIModel):
    theme: ThemeType


class ThemeUpdate(APIModel):
    theme: ThemeType


# ── Notifications ────────────────────────────────────────────────────────────


class NotificationsOut(APIModel):
    notify_email: bool
    notify_push: bool
    notify_reminders: bool
    notify_goal_updates: bool
    notify_streak_milestones: bool


class NotificationsUpdate(APIModel):
    notify_email: bool | None = None
    notify_push: bool | None = None
    notify_reminders: bool | None = None
    notify_goal_updates: bool | None = None
    notify_streak_milestones: bool | None = None


# ── General preferences ──────────────────────────────────────────────────────


class PreferencesOut(APIModel):
    language: str
    week_start: int
    date_format: str
    time_format: str


class PreferencesUpdate(APIModel):
    language: str | None = Field(None, min_length=2, max_length=10)
    week_start: int | None = Field(None, ge=0, le=6)
    date_format: str | None = Field(None, min_length=1, max_length=32)
    time_format: Literal["12h", "24h"] | None = None


# ── Aggregate ────────────────────────────────────────────────────────────────


class SettingsOut(APIModel):
    profile: ProfileOut
    theme: ThemeType
    notifications: NotificationsOut
    preferences: PreferencesOut
