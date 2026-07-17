"""Template-category routes.

Read endpoints are open to any authenticated user. Mutations require admin —
categories are global taxonomy, not per-user resources.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.dependencies import get_current_user, require_admin
from app.modules.tracker_categories.schemas import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
)
from app.modules.tracker_categories.services import TemplateCategoryService
from app.modules.users.models import User
from app.shared.schemas import MessageResponse

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> TemplateCategoryService:
    return TemplateCategoryService(db)


@router.get(
    "",
    response_model=list[CategoryOut],
    summary="List every template category",
)
async def list_categories(
    _: User = Depends(get_current_user),
    service: TemplateCategoryService = Depends(_service),
    sort: str | None = Query(
        None, description="Sort by name. Prefix '-' for descending. Default: name"
    ),
) -> list[CategoryOut]:
    rows = await service.list_all(sort=sort)
    return [CategoryOut.model_validate(row) for row in rows]


@router.get(
    "/{category_id}",
    response_model=CategoryOut,
    summary="Get a single category",
    responses={404: {"description": "Category not found"}},
)
async def get_category(
    category_id: uuid.UUID,
    _: User = Depends(get_current_user),
    service: TemplateCategoryService = Depends(_service),
) -> CategoryOut:
    return CategoryOut.model_validate(await service.get(category_id))


@router.post(
    "",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a category (admin only)",
    responses={
        409: {"description": "Category name already exists"},
        403: {"description": "Admin role required"},
    },
)
async def create_category(
    payload: CategoryCreate,
    _: User = Depends(require_admin),
    service: TemplateCategoryService = Depends(_service),
) -> CategoryOut:
    return CategoryOut.model_validate(await service.create(payload))


@router.patch(
    "/{category_id}",
    response_model=CategoryOut,
    summary="Update a category (admin only)",
    responses={
        404: {"description": "Category not found"},
        409: {"description": "Name already in use"},
        403: {"description": "Admin role required"},
    },
)
async def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    _: User = Depends(require_admin),
    service: TemplateCategoryService = Depends(_service),
) -> CategoryOut:
    return CategoryOut.model_validate(await service.update(category_id, payload))


@router.delete(
    "/{category_id}",
    response_model=MessageResponse,
    summary="Delete a category (admin only)",
    responses={
        404: {"description": "Category not found"},
        403: {"description": "Admin role required"},
    },
)
async def delete_category(
    category_id: uuid.UUID,
    _: User = Depends(require_admin),
    service: TemplateCategoryService = Depends(_service),
) -> MessageResponse:
    await service.delete(category_id)
    return MessageResponse(message="Category deleted.")
