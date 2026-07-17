"""User settings service.

Handles profile, credential changes, theme, notifications and general
preferences. Sensitive operations (password / email / username) require the
current password. Changing the password also revokes every active refresh
token, forcing other sessions to re-authenticate.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.repositories import RefreshTokenRepository
from app.modules.auth.security import hash_password, verify_password
from app.modules.users.models import User, UserPreferences
from app.modules.users.repositories import (
    UserPreferencesRepository,
    UserRepository,
)
from app.modules.users.schemas import (
    EmailChange,
    NotificationsUpdate,
    PasswordChange,
    PreferencesUpdate,
    ProfileUpdate,
    ThemeUpdate,
    UsernameChange,
)
from app.shared.exceptions import AuthenticationError, ConflictError


class UserSettingsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.prefs = UserPreferencesRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)

    # ── Profile ───────────────────────────────────────────────────────────

    async def update_profile(self, user: User, payload: ProfileUpdate) -> User:
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(user, key, value)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    # ── Credentials (current password required) ───────────────────────────

    async def change_password(self, user: User, payload: PasswordChange) -> None:
        self._verify_password(user, payload.current_password)
        user.hashed_password = hash_password(payload.new_password)
        # Invalidate all other sessions after a password change.
        await self.refresh_tokens.revoke_all_for_user(user.id)
        await self.session.commit()

    async def change_email(self, user: User, payload: EmailChange) -> User:
        self._verify_password(user, payload.current_password)
        new_email = payload.new_email.lower()
        if new_email != user.email:
            existing = await self.users.get_by_email(new_email)
            if existing is not None:
                raise ConflictError("Email is already in use.")
            user.email = new_email
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def change_username(self, user: User, payload: UsernameChange) -> User:
        self._verify_password(user, payload.current_password)
        if payload.new_username != user.username:
            existing = await self.users.get_by_username(payload.new_username)
            if existing is not None:
                raise ConflictError("Username is already in use.")
            user.username = payload.new_username
        await self.session.commit()
        await self.session.refresh(user)
        return user

    # ── Preferences (theme / notifications / general) ─────────────────────

    async def get_preferences(self, user: User) -> UserPreferences:
        prefs = await self.prefs.get_or_create(user.id)
        await self.session.commit()
        await self.session.refresh(prefs)
        return prefs

    async def update_theme(self, user: User, payload: ThemeUpdate) -> UserPreferences:
        prefs = await self.prefs.get_or_create(user.id)
        prefs.theme = payload.theme
        await self.session.commit()
        await self.session.refresh(prefs)
        return prefs

    async def update_notifications(
        self, user: User, payload: NotificationsUpdate
    ) -> UserPreferences:
        return await self._patch_prefs(user, payload.model_dump(exclude_unset=True))

    async def update_preferences(
        self, user: User, payload: PreferencesUpdate
    ) -> UserPreferences:
        return await self._patch_prefs(user, payload.model_dump(exclude_unset=True))

    # ── Internals ─────────────────────────────────────────────────────────

    async def _patch_prefs(self, user: User, values: dict) -> UserPreferences:
        prefs = await self.prefs.get_or_create(user.id)
        for key, value in values.items():
            setattr(prefs, key, value)
        await self.session.commit()
        await self.session.refresh(prefs)
        return prefs

    @staticmethod
    def _verify_password(user: User, current_password: str) -> None:
        if not verify_password(current_password, user.hashed_password):
            raise AuthenticationError("Current password is incorrect.")
