"""Pydantic v2 request / response schemas for the auth module."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import EmailStr, Field

from app.modules.users.models import Role
from app.shared.schemas import APIModel


class RegisterRequest(APIModel):
    email: EmailStr
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Alphanumeric, underscore, hyphen. 3–50 chars.",
    )
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(APIModel):
    # Accept either email or username under one field — common UX pattern.
    identifier: str = Field(..., description="Email or username")
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(APIModel):
    refresh_token: str


class LogoutRequest(APIModel):
    refresh_token: str


class TokenPair(APIModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Access token lifetime in seconds")


class UserOut(APIModel):
    id: uuid.UUID
    email: EmailStr
    username: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime
