"""Analytics HTTP routes — read-only, owner-scoped, nested under a tracker."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.analytics.range import AnalyticsView
from app.modules.analytics.schemas import FieldAnalyticsResponse, OverviewResponse
from app.modules.analytics.services import AnalyticsService
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> AnalyticsService:
    return AnalyticsService(db)


@router.get(
    "/trackers/{tracker_id}/analytics/overview",
    response_model=OverviewResponse,
    summary="Tracker analytics overview — entry volume + per-field headlines",
    responses={404: {"description": "Tracker not found"}},
)
async def analytics_overview(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: AnalyticsService = Depends(_service),
    view: AnalyticsView = Query(AnalyticsView.DAILY),
    start: date | None = Query(None, description="Range start (required for custom)"),
    end: date | None = Query(None, description="Range end (required for custom)"),
) -> OverviewResponse:
    return await service.overview(
        tracker_id=tracker_id, user_id=user.id, view=view, start=start, end=end
    )


@router.get(
    "/trackers/{tracker_id}/analytics/fields/{field_id}",
    response_model=FieldAnalyticsResponse,
    summary="Field analytics — shape depends on the field's type",
    responses={
        404: {"description": "Tracker or field not found"},
        422: {"description": "Unsupported field type or invalid range"},
    },
)
async def field_analytics(
    tracker_id: uuid.UUID,
    field_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: AnalyticsService = Depends(_service),
    view: AnalyticsView = Query(AnalyticsView.DAILY),
    start: date | None = Query(None, description="Range start (required for custom)"),
    end: date | None = Query(None, description="Range end (required for custom)"),
) -> FieldAnalyticsResponse:
    return await service.field_analytics(
        tracker_id=tracker_id,
        field_id=field_id,
        user_id=user.id,
        view=view,
        start=start,
        end=end,
    )
