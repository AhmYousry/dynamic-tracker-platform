"""User ORM model + Role enum.

The User table is owned by the `users` module because the user is a core
domain resource, not an auth-only construct. The auth module references it
but does not own it.
"""

from __future__ import annotations

import uuid
from enum import StrEnum

from sqlalchemy import Boolean, Enum, ForeignKey, SmallInteger, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Role(StrEnum):
    USER = "user"
    ADMIN = "admin"


class ThemeType(StrEnum):
    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Role] = mapped_column(
        Enum(
            Role,
            name="user_role",
            # Persist the StrEnum *values* ("user", "admin"), not the member
            # names ("USER", "ADMIN") which is SQLAlchemy's default.
            values_callable=lambda enum: [member.value for member in enum],
        ),
        nullable=False,
        default=Role.USER,
        server_default=Role.USER.value,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    # ── Profile (settings) ──────────────────────────────────────────────────
    display_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    bio: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # IANA timezone name (e.g. "Europe/Berlin"). Stored now; scheduling stays
    # UTC until per-user timezone wiring lands.
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="UTC", server_default="UTC"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"


class UserPreferences(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-user settings — theme, notification toggles, and general prefs.

    One row per user (created lazily on first access). Kept in its own table so
    the hot `users` row stays lean and preferences can grow without churn.
    """

    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    # ── Theme / general preferences ─────────────────────────────────────────
    theme: Mapped[ThemeType] = mapped_column(
        Enum(
            ThemeType,
            name="theme_type",
            values_callable=lambda enum: [m.value for m in enum],
        ),
        nullable=False,
        default=ThemeType.SYSTEM,
        server_default=ThemeType.SYSTEM.value,
    )
    language: Mapped[str] = mapped_column(
        String(10), nullable=False, default="en", server_default="en"
    )
    # 0 = Monday … 6 = Sunday.
    week_start: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )
    date_format: Mapped[str] = mapped_column(
        String(32), nullable=False, default="YYYY-MM-DD", server_default="YYYY-MM-DD"
    )
    time_format: Mapped[str] = mapped_column(
        String(8), nullable=False, default="24h", server_default="24h"
    )

    # ── Notification toggles ────────────────────────────────────────────────
    notify_email: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    notify_push: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    notify_reminders: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    notify_goal_updates: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    notify_streak_milestones: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    def __repr__(self) -> str:
        return f"<UserPreferences user_id={self.user_id} theme={self.theme}>"
