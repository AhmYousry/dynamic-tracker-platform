"""Template HTTP routes.

Read endpoints + clone are open to any authenticated user; mutations require
admin. Non-admin browsing is auto-filtered to public templates only.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import PaginationParams, get_db, pagination_params
from app.modules.auth.dependencies import get_current_user, require_admin
from app.modules.templates.schemas import (
    ClonedTrackerOut,
    TemplateCreate,
    TemplateOut,
    TemplateUpdate,
)
from app.modules.templates.services import TrackerTemplateService
from app.modules.users.models import Role, User
from app.shared.exceptions import NotFoundError
from app.shared.schemas import MessageResponse, Page

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> TrackerTemplateService:
    return TrackerTemplateService(db)


@router.get(
    "",
    response_model=Page[TemplateOut],
    summary="Browse templates — search, category filter, sort, pagination",
)
async def browse_templates(
    user: User = Depends(get_current_user),
    service: TrackerTemplateService = Depends(_service),
    pagination: PaginationParams = Depends(pagination_params),
    category_id: uuid.UUID | None = Query(None, description="Filter by category"),
    search: str | None = Query(
        None, min_length=1, max_length=100, description="Match name or description"
    ),
    is_public: bool | None = Query(
        None,
        description="Admin-only override. Non-admin requests always see public only.",
    ),
    sort: str | None = Query(
        None,
        description="Sort key(s), comma-separated. Prefix '-' for descending. "
        "Allowed: name, created_at. Default: name",
    ),
) -> Page[TemplateOut]:
    # Non-admins can only see public templates, regardless of the query string.
    effective_is_public: bool | None = is_public if user.role == Role.ADMIN else True

    items, total = await service.browse(
        category_id=category_id,
        search=search,
        is_public=effective_is_public,
        sort=sort,
        offset=pagination.offset,
        limit=pagination.limit,
    )
    return Page[TemplateOut].create(
        items=[TemplateOut.model_validate(t) for t in items],
        total=total,
        page=pagination.page,
        size=pagination.size,
    )


@router.get(
    "/{template_id}",
    response_model=TemplateOut,
    summary="Get a template with its fields",
    responses={404: {"description": "Template not found"}},
)
async def get_template(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: TrackerTemplateService = Depends(_service),
) -> TemplateOut:
    template = await service.get(template_id)
    if not template.is_public and user.role != Role.ADMIN:
        raise NotFoundError("Template not found.")
    return TemplateOut.model_validate(template)


@router.post(
    "",
    response_model=TemplateOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a template (admin only)",
    responses={
        403: {"description": "Admin role required"},
        422: {"description": "Referenced category does not exist"},
    },
)
async def create_template(
    payload: TemplateCreate,
    _: User = Depends(require_admin),
    service: TrackerTemplateService = Depends(_service),
) -> TemplateOut:
    return TemplateOut.model_validate(await service.create(payload))


@router.patch(
    "/{template_id}",
    response_model=TemplateOut,
    summary="Update a template (admin only). Pass `fields` to replace the field set.",
    responses={
        403: {"description": "Admin role required"},
        404: {"description": "Template not found"},
        422: {"description": "Referenced category does not exist"},
    },
)
async def update_template(
    template_id: uuid.UUID,
    payload: TemplateUpdate,
    _: User = Depends(require_admin),
    service: TrackerTemplateService = Depends(_service),
) -> TemplateOut:
    return TemplateOut.model_validate(await service.update(template_id, payload))


@router.delete(
    "/{template_id}",
    response_model=MessageResponse,
    summary="Delete a template (admin only)",
    responses={
        403: {"description": "Admin role required"},
        404: {"description": "Template not found"},
    },
)
async def delete_template(
    template_id: uuid.UUID,
    _: User = Depends(require_admin),
    service: TrackerTemplateService = Depends(_service),
) -> MessageResponse:
    await service.delete(template_id)
    return MessageResponse(message="Template deleted.")


@router.post(
    "/{template_id}/clone",
    response_model=ClonedTrackerOut,
    status_code=status.HTTP_201_CREATED,
    summary="Clone a template into a tracker owned by the current user",
    responses={404: {"description": "Template not found"}},
)
async def clone_template(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: TrackerTemplateService = Depends(_service),
) -> ClonedTrackerOut:
    # Hide non-public templates from non-admins entirely (404, not 403).
    template = await service.get(template_id)
    if not template.is_public and user.role != Role.ADMIN:
        raise NotFoundError("Template not found.")
    return await service.clone(template_id, user_id=user.id)
