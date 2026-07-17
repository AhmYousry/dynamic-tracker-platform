"""Auth service — orchestrates registration, login, refresh, logout.

The service owns transaction boundaries (`session.commit()`); route handlers
stay thin. It raises domain exceptions, never HTTP exceptions — translation
to HTTP happens in `app/shared/exceptions.py`.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.auth.repositories import RefreshTokenRepository
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenPair
from app.modules.auth.security import (
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.modules.users.models import Role, User
from app.modules.users.repositories import UserRepository
from app.shared.exceptions import AuthenticationError, ConflictError, NotFoundError


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)

    # ── Registration ───────────────────────────────────────────────────────

    async def register(self, payload: RegisterRequest) -> User:
        email = payload.email.lower()
        if await self.users.email_or_username_exists(email=email, username=payload.username):
            raise ConflictError("Email or username is already in use.")

        user = User(
            email=email,
            username=payload.username,
            hashed_password=hash_password(payload.password),
            role=Role.USER,
            is_active=True,
        )
        await self.users.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    # ── Login ──────────────────────────────────────────────────────────────

    async def login(self, payload: LoginRequest) -> tuple[User, TokenPair]:
        ident = payload.identifier.strip()
        user = (
            await self.users.get_by_email(ident.lower())
            if "@" in ident
            else await self.users.get_by_username(ident)
        )

        # Constant-ish-time: always run verify so timing doesn't reveal whether
        # the identifier exists. A dummy hash keeps the cost similar.
        candidate_hash = user.hashed_password if user else _DUMMY_BCRYPT_HASH
        valid = verify_password(payload.password, candidate_hash)

        if user is None or not valid:
            raise AuthenticationError("Invalid credentials.")
        if not user.is_active:
            raise AuthenticationError("Account is disabled.")

        tokens = await self._issue_token_pair(user)
        await self.session.commit()
        return user, tokens

    # ── Refresh ────────────────────────────────────────────────────────────

    async def refresh(self, refresh_token: str) -> TokenPair:
        payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
        jti: str = payload["jti"]
        user_id = uuid.UUID(payload["sub"])

        stored = await self.refresh_tokens.get_active(jti)
        if stored is None:
            raise AuthenticationError("Refresh token is not active.")

        user = await self.users.get(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User not found or inactive.")

        # Token rotation: invalidate the presented refresh token and mint a new
        # pair. Limits the blast radius if a refresh token is ever leaked.
        await self.refresh_tokens.revoke(jti)
        tokens = await self._issue_token_pair(user)
        await self.session.commit()
        return tokens

    # ── Logout ─────────────────────────────────────────────────────────────

    async def logout(self, refresh_token: str) -> None:
        try:
            payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
        except AuthenticationError:
            # Logging out with a malformed/expired token is a no-op, not an
            # error — the client wanted to forget the session anyway.
            return
        await self.refresh_tokens.revoke(payload["jti"])
        await self.session.commit()

    async def logout_all(self, user_id: uuid.UUID) -> int:
        count = await self.refresh_tokens.revoke_all_for_user(user_id)
        await self.session.commit()
        return count

    # ── User lookup ────────────────────────────────────────────────────────

    async def get_user(self, user_id: uuid.UUID) -> User:
        user = await self.users.get(user_id)
        if user is None:
            raise NotFoundError("User not found.")
        return user

    # ── Internals ──────────────────────────────────────────────────────────

    async def _issue_token_pair(self, user: User) -> TokenPair:
        access_token, _access_exp = create_access_token(
            user_id=user.id, role=user.role.value
        )
        refresh_token, jti, refresh_exp = create_refresh_token(user_id=user.id)
        await self.refresh_tokens.create(
            jti=jti,
            user_id=user.id,
            expires_at=refresh_exp,
        )
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.access_token_expire_minutes * 60,
        )


# Fixed hash used as a decoy when the identifier doesn't exist, so login timing
# doesn't reveal user existence. Value is the SHA-256-prehashed empty string
# bcrypted with cost 12 — its actual content is irrelevant.
_DUMMY_BCRYPT_HASH = (
    "$2b$12$abcdefghijklmnopqrstuOZk5pQqUwBfXIDxV6Eh.JqVkqLfQa8zG"
)
