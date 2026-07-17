"""Streak HTTP routes — nested under a tracker, owner-scoped."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.streaks.schemas import (
    BadgeOut,
    CurrentStreakOut,
    LongestStreakOut,
    StreakOut,
)
from app.modules.streaks.services import StreakService
from app.modules.users.models import User

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> StreakService:
    return StreakService(db)


@router.get(
    "/trackers/{tracker_id}/streak",
    response_model=StreakOut,
    summary="Full streak stats for a tracker",
    responses={404: {"description": "Tracker not found"}},
)
async def get_streak(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: StreakService = Depends(_service),
) -> StreakOut:
    streak = await service.get(tracker_id, user_id=user.id)
    return StreakOut(
        tracker_id=streak.tracker_id,
        current_streak=streak.current_streak,
        active_streak=service.active_streak(streak),
        longest_streak=streak.longest_streak,
        last_entry_date=streak.last_entry_date,
        is_active=service.is_active(streak),
    )


@router.get(
    "/trackers/{tracker_id}/streak/current",
    response_model=CurrentStreakOut,
    summary="Current streak endpoint",
    responses={404: {"description": "Tracker not found"}},
)
async def get_current_streak(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: StreakService = Depends(_service),
) -> CurrentStreakOut:
    streak = await service.get(tracker_id, user_id=user.id)
    return CurrentStreakOut(
        tracker_id=streak.tracker_id,
        current_streak=streak.current_streak,
        active_streak=service.active_streak(streak),
        is_active=service.is_active(streak),
        last_entry_date=streak.last_entry_date,
    )


@router.get(
    "/trackers/{tracker_id}/streak/longest",
    response_model=LongestStreakOut,
    summary="Longest streak endpoint",
    responses={404: {"description": "Tracker not found"}},
)
async def get_longest_streak(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: StreakService = Depends(_service),
) -> LongestStreakOut:
    streak = await service.get(tracker_id, user_id=user.id)
    return LongestStreakOut(
        tracker_id=streak.tracker_id, longest_streak=streak.longest_streak
    )


@router.get(
    "/trackers/{tracker_id}/streak/badges",
    response_model=list[BadgeOut],
    summary="Achievement badges for a tracker's streak",
    responses={404: {"description": "Tracker not found"}},
)
async def get_streak_badges(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: StreakService = Depends(_service),
) -> list[BadgeOut]:
    badges = await service.badges(tracker_id, user_id=user.id)
    # EarnedBadge is a slotted dataclass (no __dict__); APIModel's
    # from_attributes lets Pydantic read its fields directly.
    return [BadgeOut.model_validate(b) for b in badges]


@router.post(
    "/trackers/{tracker_id}/streak/recalculate",
    response_model=StreakOut,
    summary="Force a full recompute of the streak from entry history",
    responses={404: {"description": "Tracker not found"}},
)
async def recalculate_streak(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: StreakService = Depends(_service),
) -> StreakOut:
    streak = await service.force_recalculate(tracker_id, user_id=user.id)
    return StreakOut(
        tracker_id=streak.tracker_id,
        current_streak=streak.current_streak,
        active_streak=service.active_streak(streak),
        longest_streak=streak.longest_streak,
        last_entry_date=streak.last_entry_date,
        is_active=service.is_active(streak),
    )
