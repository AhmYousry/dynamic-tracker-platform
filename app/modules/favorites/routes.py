"""Favorite HTTP routes.

Add/remove are expressed as a sub-resource of a tracker; the favorites list is
a top-level collection. Reuses `TrackerSummary` for output so favorites and the
tracker list share one shape.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.favorites.services import FavoriteService
from app.modules.trackers.schemas import TrackerSummary
from app.modules.users.models import User

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> FavoriteService:
    return FavoriteService(db)


@router.put(
    "/trackers/{tracker_id}/favorite",
    response_model=TrackerSummary,
    summary="Add a tracker to favorites (idempotent)",
    responses={404: {"description": "Tracker not found"}},
)
async def add_favorite(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: FavoriteService = Depends(_service),
) -> TrackerSummary:
    return TrackerSummary.model_validate(
        await service.add(tracker_id, user_id=user.id)
    )


@router.delete(
    "/trackers/{tracker_id}/favorite",
    response_model=TrackerSummary,
    summary="Remove a tracker from favorites (idempotent)",
    responses={404: {"description": "Tracker not found"}},
)
async def remove_favorite(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: FavoriteService = Depends(_service),
) -> TrackerSummary:
    return TrackerSummary.model_validate(
        await service.remove(tracker_id, user_id=user.id)
    )


@router.get(
    "/favorites",
    response_model=list[TrackerSummary],
    summary="List favorited trackers",
)
async def list_favorites(
    user: User = Depends(get_current_user),
    service: FavoriteService = Depends(_service),
    archived: bool | None = Query(
        None, description="true=archived only, false=active only, omit=both"
    ),
    sort: str | None = Query(
        None,
        description="Sort key(s), comma-separated. Prefix '-' for descending. "
        "Allowed: created_at, updated_at, name. Default: -created_at",
    ),
) -> list[TrackerSummary]:
    trackers = await service.list(user_id=user.id, is_archived=archived, sort=sort)
    return [TrackerSummary.model_validate(t) for t in trackers]
