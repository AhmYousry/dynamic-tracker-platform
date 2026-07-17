"""Auth-related FastAPI dependencies.

`get_current_user` and `require_role` are the two building blocks every
protected route should use. `require_role` returns a dependency, so call it
in the route signature: `Depends(require_role(Role.ADMIN))`.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.security import TokenType, decode_token
from app.modules.auth.services import AuthService
from app.modules.users.models import Role, User
from app.shared.exceptions import AuthenticationError, AuthorizationError

# `auto_error=False` lets us raise our own AuthenticationError (handled by the
# domain exception handler) instead of FastAPI's stock 403.
_bearer = HTTPBearer(auto_error=False, description="JWT access token")


async def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    service: AuthService = Depends(get_auth_service),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing or malformed Authorization header.")

    payload = decode_token(credentials.credentials, expected_type=TokenType.ACCESS)
    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise AuthenticationError("Token subject is invalid.") from exc

    user = await service.get_user(user_id)
    if not user.is_active:
        raise AuthenticationError("Account is disabled.")
    return user


def require_role(
    *allowed: Role,
) -> Callable[[User], Coroutine[Any, Any, User]]:
    """Build a dependency that allows only the listed roles."""

    async def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise AuthorizationError(
                "Insufficient permissions.",
                details={"required": [r.value for r in allowed]},
            )
        return user

    return _checker


# Convenience aliases for the most common policies.
require_admin = require_role(Role.ADMIN)
