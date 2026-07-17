"""Reminder HTTP routes — top-level, owner-scoped."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.reminders.schemas import (
    ReminderCreate,
    ReminderOut,
    ReminderUpdate,
)
from app.modules.reminders.services import ReminderService
from app.modules.users.models import User
from app.shared.schemas import MessageResponse

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> ReminderService:
    return ReminderService(db)


@router.post(
    "",
    response_model=ReminderOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a reminder",
    responses={422: {"description": "Schedule validation error"}},
)
async def create_reminder(
    payload: ReminderCreate,
    user: User = Depends(get_current_user),
    service: ReminderService = Depends(_service),
) -> ReminderOut:
    return ReminderOut.model_validate(await service.create(payload, user_id=user.id))


@router.get(
    "",
    response_model=list[ReminderOut],
    summary="List the current user's reminders",
)
async def list_reminders(
    user: User = Depends(get_current_user),
    service: ReminderService = Depends(_service),
    tracker_id: uuid.UUID | None = Query(None, description="Filter by tracker"),
    enabled: bool | None = Query(None, description="Filter by enabled state"),
    sort: str | None = Query(
        None,
        description="Sort key(s), comma-separated. Prefix '-' for descending. "
        "Allowed: created_at, reminder_time, title, next_fire_at. Default: -created_at",
    ),
) -> list[ReminderOut]:
    reminders = await service.list(
        user_id=user.id, tracker_id=tracker_id, enabled=enabled, sort=sort
    )
    return [ReminderOut.model_validate(r) for r in reminders]


@router.get(
    "/{reminder_id}",
    response_model=ReminderOut,
    summary="Get a reminder",
    responses={404: {"description": "Reminder not found"}},
)
async def get_reminder(
    reminder_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: ReminderService = Depends(_service),
) -> ReminderOut:
    return ReminderOut.model_validate(await service.get(reminder_id, user_id=user.id))


@router.patch(
    "/{reminder_id}",
    response_model=ReminderOut,
    summary="Update a reminder",
    responses={
        404: {"description": "Reminder not found"},
        422: {"description": "Schedule validation error"},
    },
)
async def update_reminder(
    reminder_id: uuid.UUID,
    payload: ReminderUpdate,
    user: User = Depends(get_current_user),
    service: ReminderService = Depends(_service),
) -> ReminderOut:
    return ReminderOut.model_validate(
        await service.update(reminder_id, payload, user_id=user.id)
    )


@router.delete(
    "/{reminder_id}",
    response_model=MessageResponse,
    summary="Delete a reminder",
    responses={404: {"description": "Reminder not found"}},
)
async def delete_reminder(
    reminder_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: ReminderService = Depends(_service),
) -> MessageResponse:
    await service.delete(reminder_id, user_id=user.id)
    return MessageResponse(message="Reminder deleted.")


@router.post(
    "/{reminder_id}/enable",
    response_model=ReminderOut,
    summary="Enable a reminder (recomputes its next fire time)",
    responses={404: {"description": "Reminder not found"}},
)
async def enable_reminder(
    reminder_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: ReminderService = Depends(_service),
) -> ReminderOut:
    return ReminderOut.model_validate(
        await service.set_enabled(reminder_id, user_id=user.id, enabled=True)
    )


@router.post(
    "/{reminder_id}/disable",
    response_model=ReminderOut,
    summary="Disable a reminder (stops it from firing)",
    responses={404: {"description": "Reminder not found"}},
)
async def disable_reminder(
    reminder_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: ReminderService = Depends(_service),
) -> ReminderOut:
    return ReminderOut.model_validate(
        await service.set_enabled(reminder_id, user_id=user.id, enabled=False)
    )
