"""Entry HTTP routes.

Create/list are nested under a tracker; get/edit/delete address an entry
directly. All operations are owner-scoped via the service layer.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import PaginationParams, get_db, pagination_params
from app.modules.auth.dependencies import get_current_user
from app.modules.entries.models import TrackerEntry
from app.modules.entries.schemas import EntryCreate, EntryOut, EntryUpdate
from app.modules.entries.services import EntryService
from app.modules.users.models import User
from app.shared.schemas import MessageResponse, Page

router = APIRouter()


def _service(db: AsyncSession = Depends(get_db)) -> EntryService:
    return EntryService(db)


async def _to_out(service: EntryService, entry: TrackerEntry) -> EntryOut:
    return EntryOut(
        id=entry.id,
        tracker_id=entry.tracker_id,
        user_id=entry.user_id,
        created_at=entry.created_at,
        values=await service.serialize(entry),
    )


@router.post(
    "/trackers/{tracker_id}/entries",
    response_model=EntryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an entry for a tracker",
    responses={
        404: {"description": "Tracker not found"},
        422: {"description": "Entry values failed validation"},
    },
)
async def create_entry(
    tracker_id: uuid.UUID,
    payload: EntryCreate,
    user: User = Depends(get_current_user),
    service: EntryService = Depends(_service),
) -> EntryOut:
    entry = await service.create(tracker_id, payload, user_id=user.id)
    return await _to_out(service, entry)


@router.get(
    "/trackers/{tracker_id}/entries",
    response_model=Page[EntryOut],
    summary="List a tracker's entries (most recent first)",
    responses={404: {"description": "Tracker not found"}},
)
async def list_entries(
    tracker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: EntryService = Depends(_service),
    pagination: PaginationParams = Depends(pagination_params),
    sort: str | None = Query(
        None,
        description="Sort by created_at. Prefix '-' for descending. "
        "Default: -created_at (most recent first)",
    ),
) -> Page[EntryOut]:
    entries, total = await service.list(
        tracker_id=tracker_id,
        user_id=user.id,
        sort=sort,
        offset=pagination.offset,
        limit=pagination.limit,
    )
    items = [await _to_out(service, e) for e in entries]
    return Page[EntryOut].create(
        items=items, total=total, page=pagination.page, size=pagination.size
    )


@router.get(
    "/entries/{entry_id}",
    response_model=EntryOut,
    summary="Get a single entry",
    responses={404: {"description": "Entry not found"}},
)
async def get_entry(
    entry_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: EntryService = Depends(_service),
) -> EntryOut:
    entry = await service.get(entry_id, user_id=user.id)
    return await _to_out(service, entry)


@router.put(
    "/entries/{entry_id}",
    response_model=EntryOut,
    summary="Edit an entry (replaces its full value set, re-validated)",
    responses={
        404: {"description": "Entry not found"},
        422: {"description": "Entry values failed validation"},
    },
)
async def update_entry(
    entry_id: uuid.UUID,
    payload: EntryUpdate,
    user: User = Depends(get_current_user),
    service: EntryService = Depends(_service),
) -> EntryOut:
    entry = await service.update(entry_id, payload, user_id=user.id)
    return await _to_out(service, entry)


@router.delete(
    "/entries/{entry_id}",
    response_model=MessageResponse,
    summary="Delete an entry",
    responses={404: {"description": "Entry not found"}},
)
async def delete_entry(
    entry_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: EntryService = Depends(_service),
) -> MessageResponse:
    await service.delete(entry_id, user_id=user.id)
    return MessageResponse(message="Entry deleted.")
