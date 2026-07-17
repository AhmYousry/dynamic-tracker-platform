"""Dashboard-widget HTTP routes — owner-scoped."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User
from app.modules.widgets.schemas import (
    WidgetConfigure,
    WidgetCreate,
    WidgetOut,
    WidgetReorder,
    WidgetTypeOut,
)
from app.modules.widgets.services import WidgetService
from app.modules.widgets.widget_types import WIDGET_REGISTRY
from app.shared.schemas import MessageResponse

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> WidgetService:
    return WidgetService(db)


@router.get(
    "/widget-types",
    response_model=list[WidgetTypeOut],
    summary="Catalog of available widget types and their config schemas",
)
async def list_widget_types(
    _: User = Depends(get_current_user),
) -> list[WidgetTypeOut]:
    return [
        WidgetTypeOut(
            type=spec.type,
            label=spec.label,
            config_schema=spec.config_model.model_json_schema(),
        )
        for spec in WIDGET_REGISTRY.values()
    ]


@router.get(
    "/widgets",
    response_model=list[WidgetOut],
    summary="List the current user's dashboard widgets (ordered)",
)
async def list_widgets(
    user: User = Depends(get_current_user),
    service: WidgetService = Depends(_service),
) -> list[WidgetOut]:
    widgets = await service.list(user_id=user.id)
    return [WidgetOut.model_validate(w) for w in widgets]


@router.post(
    "/widgets",
    response_model=WidgetOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a widget to the dashboard",
    responses={422: {"description": "Unknown type or invalid configuration"}},
)
async def add_widget(
    payload: WidgetCreate,
    user: User = Depends(get_current_user),
    service: WidgetService = Depends(_service),
) -> WidgetOut:
    return WidgetOut.model_validate(await service.add(payload, user_id=user.id))


@router.put(
    "/widgets/reorder",
    response_model=list[WidgetOut],
    summary="Reorder the dashboard — send all widget ids in the desired order",
    responses={422: {"description": "ids must be a full permutation of your widgets"}},
)
async def reorder_widgets(
    payload: WidgetReorder,
    user: User = Depends(get_current_user),
    service: WidgetService = Depends(_service),
) -> list[WidgetOut]:
    widgets = await service.reorder(payload.ordered_ids, user_id=user.id)
    return [WidgetOut.model_validate(w) for w in widgets]


@router.patch(
    "/widgets/{widget_id}",
    response_model=WidgetOut,
    summary="Reconfigure a widget (type is immutable)",
    responses={
        404: {"description": "Widget not found"},
        422: {"description": "Invalid configuration"},
    },
)
async def configure_widget(
    widget_id: uuid.UUID,
    payload: WidgetConfigure,
    user: User = Depends(get_current_user),
    service: WidgetService = Depends(_service),
) -> WidgetOut:
    return WidgetOut.model_validate(
        await service.configure(widget_id, payload, user_id=user.id)
    )


@router.delete(
    "/widgets/{widget_id}",
    response_model=MessageResponse,
    summary="Remove a widget",
    responses={404: {"description": "Widget not found"}},
)
async def remove_widget(
    widget_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: WidgetService = Depends(_service),
) -> MessageResponse:
    await service.remove(widget_id, user_id=user.id)
    return MessageResponse(message="Widget removed.")
