"""Tracker service — owner-scoped CRUD, archive/restore, list/search.

Every method takes the acting `user_id` and refuses to touch trackers owned by
anyone else (surfaced as 404, never 403 — we don't reveal existence).
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.templates.repositories import TrackerTemplateRepository
from app.modules.trackers.models import Tracker, TrackerField
from app.modules.trackers.repositories import TrackerRepository
from app.modules.trackers.schemas import (
    TrackerCreate,
    TrackerFieldInput,
    TrackerUpdate,
)
from app.shared.exceptions import NotFoundError, ValidationError


class TrackerService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = TrackerRepository(session)
        self.templates = TrackerTemplateRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────

    async def get(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> Tracker:
        tracker = await self.repo.get_owned(tracker_id, user_id=user_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        return tracker

    async def list(
        self,
        *,
        user_id: uuid.UUID,
        search: str | None,
        is_archived: bool | None,
        is_favorite: bool | None,
        sort: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Tracker], int]:
        return await self.repo.list_owned(
            user_id=user_id,
            search=search,
            is_archived=is_archived,
            is_favorite=is_favorite,
            sort=sort,
            offset=offset,
            limit=limit,
        )

    # ── Create / update / delete ──────────────────────────────────────────

    async def create(self, payload: TrackerCreate, *, user_id: uuid.UUID) -> Tracker:
        await self._validate_template(payload.template_id)

        tracker = Tracker(
            user_id=user_id,
            source_template_id=payload.template_id,
            name=payload.name,
            icon=payload.icon,
            color=payload.color,
        )
        tracker.fields = [
            self._build_field(field, index) for index, field in enumerate(payload.fields)
        ]
        self.session.add(tracker)
        await self.session.commit()
        await self.session.refresh(tracker, attribute_names=["fields"])
        return tracker

    async def update(
        self, tracker_id: uuid.UUID, payload: TrackerUpdate, *, user_id: uuid.UUID
    ) -> Tracker:
        tracker = await self.get(tracker_id, user_id=user_id)

        for attr in ("name", "icon", "color"):
            if attr in payload.model_fields_set:
                setattr(tracker, attr, getattr(payload, attr))

        # Fields: replace-all-or-leave-alone. delete-orphan cascade removes the
        # rows no longer present in the collection.
        if payload.fields is not None:
            tracker.fields = [
                self._build_field(field, index)
                for index, field in enumerate(payload.fields)
            ]

        await self.session.commit()
        # Re-fetch with fields eagerly loaded (see _set_archived for rationale).
        return await self.get(tracker_id, user_id=user_id)

    async def delete(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> None:
        tracker = await self.get(tracker_id, user_id=user_id)
        await self.repo.delete(tracker)
        await self.session.commit()

    # ── Archive / restore ─────────────────────────────────────────────────

    async def archive(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> Tracker:
        return await self._set_archived(tracker_id, user_id=user_id, archived=True)

    async def restore(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> Tracker:
        return await self._set_archived(tracker_id, user_id=user_id, archived=False)

    async def _set_archived(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID, archived: bool
    ) -> Tracker:
        tracker = await self.get(tracker_id, user_id=user_id)
        if tracker.is_archived != archived:
            tracker.is_archived = archived
            await self.session.commit()
        # Re-fetch so `fields` is eagerly loaded for serialization — a bare
        # refresh of a selectin relationship can leave it in a lazy state,
        # which then trips MissingGreenlet during (sync) Pydantic validation.
        return await self.get(tracker_id, user_id=user_id)

    # ── Internals ─────────────────────────────────────────────────────────

    @staticmethod
    def _build_field(payload: TrackerFieldInput, index: int) -> TrackerField:
        return TrackerField(
            field_name=payload.field_name,
            field_type=payload.field_type.to_field_type(),
            required=payload.required,
            unit=payload.unit,
            options_json=dict(payload.options_json or {}),
            display_order=payload.display_order if payload.display_order is not None else index,
        )

    async def _validate_template(self, template_id: uuid.UUID | None) -> None:
        if template_id is None:
            return
        if await self.templates.get(template_id) is None:
            raise ValidationError(
                "Referenced template does not exist.",
                details={"template_id": str(template_id)},
            )
