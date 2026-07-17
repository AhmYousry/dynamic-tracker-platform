"""Auth HTTP routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.modules.auth.dependencies import get_auth_service, get_current_user
from app.modules.auth.schemas import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserOut,
)
from app.modules.auth.services import AuthService
from app.modules.users.models import User
from app.shared.schemas import MessageResponse

router = APIRouter()


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    responses={409: {"description": "Email or username already in use"}},
)
async def register(
    payload: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
) -> User:
    return await service.register(payload)


@router.post(
    "/login",
    response_model=TokenPair,
    summary="Exchange credentials for an access + refresh token pair",
    responses={401: {"description": "Invalid credentials or disabled account"}},
)
async def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    _user, tokens = await service.login(payload)
    return tokens


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Rotate a refresh token for a new pair",
    responses={401: {"description": "Refresh token is invalid, expired, or revoked"}},
)
async def refresh(
    payload: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    return await service.refresh(payload.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke a refresh token (best-effort)",
)
async def logout(
    payload: LogoutRequest,
    service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    await service.logout(payload.refresh_token)
    return MessageResponse(message="Logged out.")


@router.post(
    "/logout-all",
    response_model=MessageResponse,
    summary="Revoke every active refresh token for the current user",
)
async def logout_all(
    user: User = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    count = await service.logout_all(user.id)
    return MessageResponse(message=f"Revoked {count} session(s).")


@router.get(
    "/me",
    response_model=UserOut,
    summary="Return the authenticated user",
    responses={401: {"description": "Missing, invalid, or expired access token"}},
)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
