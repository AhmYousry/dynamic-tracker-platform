"""Password hashing + JWT primitives.

`bcrypt` is the password hasher, but it has a quirk: it silently truncates
inputs longer than 72 bytes. To remove that footgun (and accept passwords of
any length safely) we pre-hash with SHA-256 + base64 — the same approach
passlib's `bcrypt_sha256` scheme uses.
"""

from __future__ import annotations

import base64
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any

import bcrypt
import jwt

from app.core.config import settings
from app.shared.exceptions import AuthenticationError


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


# ── Password hashing ────────────────────────────────────────────────────────


def _prepare(password: str) -> bytes:
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(_prepare(plain), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_prepare(plain), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ── JWT ─────────────────────────────────────────────────────────────────────


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _encode(
    *,
    subject: str,
    token_type: TokenType,
    expires_delta: timedelta,
    extra: dict[str, Any] | None = None,
) -> tuple[str, str, datetime]:
    issued_at = _now()
    expires_at = issued_at + expires_delta
    jti = uuid.uuid4().hex

    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": token_type.value,
        "jti": jti,
    }
    if extra:
        payload.update(extra)

    token = jwt.encode(
        payload,
        settings.secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    return token, jti, expires_at


def create_access_token(*, user_id: uuid.UUID, role: str) -> tuple[str, datetime]:
    token, _jti, exp = _encode(
        subject=str(user_id),
        token_type=TokenType.ACCESS,
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        extra={"role": role},
    )
    return token, exp


def create_refresh_token(*, user_id: uuid.UUID) -> tuple[str, str, datetime]:
    """Return (token, jti, expires_at). Caller persists the jti."""
    return _encode(
        subject=str(user_id),
        token_type=TokenType.REFRESH,
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str, *, expected_type: TokenType) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid token.") from exc

    if payload.get("type") != expected_type.value:
        raise AuthenticationError(f"Expected a {expected_type.value} token.")
    return payload
