"""Tracker HTTP routes — all owner-scoped to the authenticated user."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import PaginationParams, get_db, pagination_params
from app.modules.auth.dependencies import get_current_user
from app.modules.trackers.schemas import (
    TrackerCreate,
    TrackerOut,
    TrackerSummary,
    TrackerUpdate,
)
from app.modules.trackers.services import TrackerService
from app.modules.users.models import User
from app.shared.schemas import MessageResponse, Page

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> TrackerService:
    return TrackerService(db)


@router.get(
    "",
    response_model=Page[TrackerSummary],
    summary="List / search / filter / sort the current user's trackers",
)
async def list_trackers(
    user: User = Depends(get_current_user),
    service: TrackerService = Depends(_service),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(
        None, min_length=1, max_length=100, description="Match tracker name"
    ),
    archived: bool | None = Query(
        None,
        description="true=only archived, false=only active, omit=both",
    ),
    favorite: bool | None = Query(
        None, description="true=only favorites, false=only non-favorites, omit=both"
    ),
    sort: str | None = Query(
        None,
        description="Sort key(s), comma-separated. Prefix '-' for descending. "
        "Allowed: created_at, updated_at, name, is_favorite. Default: -created_at",
    ),
) -> Page[TrackerSummary]:
    items, total = await service.list(
        user_id=user.id,
        search=search,
        is_archived=archived,
        is_favorite=favorite,
        sort=sort,
        offset=pagination.offset,
        limit=pagination.limit,
    )
    return Page[TrackerSummary].create(
        items=[TrackerSummary.model_validate(t) for t in items],
        total=total,
        page=pagination.page,
        size=pagination.size,
    )


@router.post(
    "",
    response_model=TrackerOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom tracker with dynamic fields",
    responses={422: {"description": "Validation error (fields, template, etc.)"}},
)
async def create_tracker(
    payload: TrackerCreate,
    user: User = Depends(get_current_user),
    service: TrackerService = Depends(_service),
) -> TrackerOut:
    return TrackerOut.model_validate(await service.create(payload, user_id=user.id))


@router.get(
    "/{tracker_id}",
    response_model=TrackerOut,
    summary="Get one tracker with its fields",
    responses={404: {"description": "Tracker not found"}},
)
async def get_tracker(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: TrackerService = Depends(_service),
) -> TrackerOut:
    return TrackerOut.model_validate(await service.get(tracker_id, user_id=user.id))


@router.patch(
    "/{tracker_id}",
    response_model=TrackerOut,
    summary="Update a tracker. Pass `fields` to replace the field set.",
    responses={
        404: {"description": "Tracker not found"},
        422: {"description": "Validation error"},
    },
)
async def update_tracker(
    tracker_id: uuid.UUID,
    payload: TrackerUpdate,
    user: User = Depends(get_current_user),
    service: TrackerService = Depends(_service),
) -> TrackerOut:
    return TrackerOut.model_validate(
        await service.update(tracker_id, payload, user_id=user.id)
    )


@router.delete(
    "/{tracker_id}",
    response_model=MessageResponse,
    summary="Permanently delete a tracker (and its fields)",
    responses={404: {"description": "Tracker not found"}},
)
async def delete_tracker(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: TrackerService = Depends(_service),
) -> MessageResponse:
    await service.delete(tracker_id, user_id=user.id)
    return MessageResponse(message="Tracker deleted.")


@router.post(
    "/{tracker_id}/archive",
    response_model=TrackerOut,
    summary="Archive a tracker (soft hide — reversible)",
    responses={404: {"description": "Tracker not found"}},
)
async def archive_tracker(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: TrackerService = Depends(_service),
) -> TrackerOut:
    return TrackerOut.model_validate(await service.archive(tracker_id, user_id=user.id))


@router.post(
    "/{tracker_id}/restore",
    response_model=TrackerOut,
    summary="Restore a previously archived tracker",
    responses={404: {"description": "Tracker not found"}},
)
async def restore_tracker(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: TrackerService = Depends(_service),
) -> TrackerOut:
    return TrackerOut.model_validate(await service.restore(tracker_id, user_id=user.id))
