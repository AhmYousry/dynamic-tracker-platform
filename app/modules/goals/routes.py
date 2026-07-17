"""Goal HTTP routes.

Create/list are nested under a tracker; get/update/delete/progress/statistics
address a goal directly. All operations are owner-scoped via the service.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.goals.schemas import (
    GoalCreate,
    GoalOut,
    GoalProgressOut,
    GoalStatisticsOut,
    GoalUpdate,
)
from app.modules.goals.services import GoalService
from app.modules.users.models import User
from app.shared.schemas import MessageResponse

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> GoalService:
    return GoalService(db)


@router.post(
    "/trackers/{tracker_id}/goals",
    response_model=GoalOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a goal for a tracker",
    responses={
        404: {"description": "Tracker not found"},
        422: {"description": "Validation error (field/aggregation/dates)"},
    },
)
async def create_goal(
    tracker_id: uuid.UUID,
    payload: GoalCreate,
    user: User = Depends(get_current_user),
    service: GoalService = Depends(_service),
) -> GoalOut:
    return GoalOut.model_validate(
        await service.create(tracker_id, payload, user_id=user.id)
    )


@router.get(
    "/trackers/{tracker_id}/goals",
    response_model=list[GoalOut],
    summary="List a tracker's goals",
    responses={404: {"description": "Tracker not found"}},
)
async def list_goals(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: GoalService = Depends(_service),
) -> list[GoalOut]:
    goals = await service.list_for_tracker(tracker_id, user_id=user.id)
    return [GoalOut.model_validate(g) for g in goals]


@router.get(
    "/goals/{goal_id}",
    response_model=GoalOut,
    summary="Get a goal",
    responses={404: {"description": "Goal not found"}},
)
async def get_goal(
    goal_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: GoalService = Depends(_service),
) -> GoalOut:
    return GoalOut.model_validate(await service.get(goal_id, user_id=user.id))


@router.patch(
    "/goals/{goal_id}",
    response_model=GoalOut,
    summary="Update a goal",
    responses={
        404: {"description": "Goal not found"},
        422: {"description": "Validation error"},
    },
)
async def update_goal(
    goal_id: uuid.UUID,
    payload: GoalUpdate,
    user: User = Depends(get_current_user),
    service: GoalService = Depends(_service),
) -> GoalOut:
    return GoalOut.model_validate(
        await service.update(goal_id, payload, user_id=user.id)
    )


@router.delete(
    "/goals/{goal_id}",
    response_model=MessageResponse,
    summary="Delete a goal",
    responses={404: {"description": "Goal not found"}},
)
async def delete_goal(
    goal_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: GoalService = Depends(_service),
) -> MessageResponse:
    await service.delete(goal_id, user_id=user.id)
    return MessageResponse(message="Goal deleted.")


@router.get(
    "/goals/{goal_id}/progress",
    response_model=GoalProgressOut,
    summary="Progress for the current period",
    responses={404: {"description": "Goal not found"}},
)
async def goal_progress(
    goal_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: GoalService = Depends(_service),
) -> GoalProgressOut:
    return await service.progress(goal_id, user_id=user.id)


@router.get(
    "/goals/{goal_id}/statistics",
    response_model=GoalStatisticsOut,
    summary="Aggregate statistics across all periods (success rate, streaks)",
    responses={404: {"description": "Goal not found"}},
)
async def goal_statistics(
    goal_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: GoalService = Depends(_service),
) -> GoalStatisticsOut:
    return await service.statistics(goal_id, user_id=user.id)
