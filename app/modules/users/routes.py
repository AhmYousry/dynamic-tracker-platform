"""User settings routes — all scoped to the authenticated user."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User
from app.modules.users.schemas import (
    EmailChange,
    NotificationsOut,
    NotificationsUpdate,
    PasswordChange,
    PreferencesOut,
    PreferencesUpdate,
    ProfileOut,
    ProfileUpdate,
    SettingsOut,
    ThemeOut,
    ThemeUpdate,
    UsernameChange,
)
from app.modules.users.services import UserSettingsService
from app.shared.schemas import MessageResponse

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> UserSettingsService:
    return UserSettingsService(db)


# ── Aggregate ────────────────────────────────────────────────────────────────


@router.get("", response_model=SettingsOut, summary="All settings for the current user")
async def get_settings(
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> SettingsOut:
    prefs = await service.get_preferences(user)
    return SettingsOut(
        profile=ProfileOut.model_validate(user),
        theme=prefs.theme,
        notifications=NotificationsOut.model_validate(prefs),
        preferences=PreferencesOut.model_validate(prefs),
    )


# ── Profile ──────────────────────────────────────────────────────────────────


@router.get("/profile", response_model=ProfileOut, summary="Get profile")
async def get_profile(user: User = Depends(get_current_user)) -> ProfileOut:
    return ProfileOut.model_validate(user)


@router.patch("/profile", response_model=ProfileOut, summary="Update profile")
async def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> ProfileOut:
    return ProfileOut.model_validate(await service.update_profile(user, payload))


# ── Credentials ──────────────────────────────────────────────────────────────


@router.put(
    "/password",
    response_model=MessageResponse,
    summary="Change password (revokes other sessions)",
    responses={401: {"description": "Current password incorrect"}},
)
async def change_password(
    payload: PasswordChange,
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> MessageResponse:
    await service.change_password(user, payload)
    return MessageResponse(message="Password updated.")


@router.put(
    "/email",
    response_model=ProfileOut,
    summary="Change email",
    responses={
        401: {"description": "Current password incorrect"},
        409: {"description": "Email already in use"},
    },
)
async def change_email(
    payload: EmailChange,
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> ProfileOut:
    return ProfileOut.model_validate(await service.change_email(user, payload))


@router.put(
    "/username",
    response_model=ProfileOut,
    summary="Change username",
    responses={
        401: {"description": "Current password incorrect"},
        409: {"description": "Username already in use"},
    },
)
async def change_username(
    payload: UsernameChange,
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> ProfileOut:
    return ProfileOut.model_validate(await service.change_username(user, payload))


# ── Theme ────────────────────────────────────────────────────────────────────


@router.get("/theme", response_model=ThemeOut, summary="Get theme")
async def get_theme(
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> ThemeOut:
    prefs = await service.get_preferences(user)
    return ThemeOut(theme=prefs.theme)


@router.patch("/theme", response_model=ThemeOut, summary="Update theme")
async def update_theme(
    payload: ThemeUpdate,
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> ThemeOut:
    prefs = await service.update_theme(user, payload)
    return ThemeOut(theme=prefs.theme)


# ── Notifications ────────────────────────────────────────────────────────────


@router.get("/notifications", response_model=NotificationsOut, summary="Get notification settings")
async def get_notifications(
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> NotificationsOut:
    prefs = await service.get_preferences(user)
    return NotificationsOut.model_validate(prefs)


@router.patch(
    "/notifications",
    response_model=NotificationsOut,
    summary="Update notification settings",
)
async def update_notifications(
    payload: NotificationsUpdate,
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> NotificationsOut:
    prefs = await service.update_notifications(user, payload)
    return NotificationsOut.model_validate(prefs)


# ── General preferences ──────────────────────────────────────────────────────


@router.get("/preferences", response_model=PreferencesOut, summary="Get preferences")
async def get_preferences(
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> PreferencesOut:
    prefs = await service.get_preferences(user)
    return PreferencesOut.model_validate(prefs)


@router.patch("/preferences", response_model=PreferencesOut, summary="Update preferences")
async def update_preferences(
    payload: PreferencesUpdate,
    user: User = Depends(get_current_user),
    service: UserSettingsService = Depends(_service),
) -> PreferencesOut:
    prefs = await service.update_preferences(user, payload)
    return PreferencesOut.model_validate(prefs)
