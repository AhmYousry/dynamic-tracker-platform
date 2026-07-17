"""Template service — CRUD, browse, clone."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.templates.models import TrackerTemplate, TrackerTemplateField
from app.modules.templates.repositories import TrackerTemplateRepository
from app.modules.templates.schemas import (
    ClonedTrackerOut,
    TemplateCreate,
    TemplateFieldInput,
    TemplateUpdate,
)
from app.modules.tracker_categories.repositories import TemplateCategoryRepository
from app.modules.trackers.models import Tracker, TrackerField
from app.modules.trackers.repositories import TrackerFieldRepository, TrackerRepository
from app.shared.exceptions import NotFoundError, ValidationError


class TrackerTemplateService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = TrackerTemplateRepository(session)
        self.categories = TemplateCategoryRepository(session)
        self.trackers = TrackerRepository(session)
        self.tracker_fields = TrackerFieldRepository(session)

    # ── Browse ─────────────────────────────────────────────────────────────

    async def browse(
        self,
        *,
        category_id: uuid.UUID | None,
        search: str | None,
        is_public: bool | None,
        sort: str | None = None,
        offset: int,
        limit: int,
    ) -> tuple[list[TrackerTemplate], int]:
        return await self.repo.search(
            category_id=category_id,
            search=search,
            is_public=is_public,
            sort=sort,
            offset=offset,
            limit=limit,
        )

    async def get(self, template_id: uuid.UUID) -> TrackerTemplate:
        template = await self.repo.get_with_fields(template_id)
        if template is None:
            raise NotFoundError("Template not found.")
        return template

    # ── Mutations ──────────────────────────────────────────────────────────

    async def create(self, payload: TemplateCreate) -> TrackerTemplate:
        await self._validate_category(payload.category_id)

        template = TrackerTemplate(
            category_id=payload.category_id,
            name=payload.name,
            description=payload.description,
            icon=payload.icon,
            color=payload.color,
            is_public=payload.is_public,
        )
        template.fields = [
            self._build_field(field) for field in payload.fields
        ]
        self.session.add(template)
        await self.session.commit()
        await self.session.refresh(template, attribute_names=["fields"])
        return template

    async def update(
        self, template_id: uuid.UUID, payload: TemplateUpdate
    ) -> TrackerTemplate:
        template = await self.get(template_id)

        if payload.category_id is not None:
            await self._validate_category(payload.category_id)

        # Scalar columns.
        for attr in ("name", "description", "icon", "color", "category_id", "is_public"):
            value = getattr(payload, attr)
            if value is not None or attr in payload.model_fields_set:
                setattr(template, attr, value)

        # Fields are replace-all-or-leave-alone. cascade=delete-orphan handles
        # the removal of any field reassigned out of the collection.
        if payload.fields is not None:
            template.fields = [self._build_field(field) for field in payload.fields]

        await self.session.commit()
        await self.session.refresh(template, attribute_names=["fields"])
        return template

    async def delete(self, template_id: uuid.UUID) -> None:
        template = await self.get(template_id)
        await self.repo.delete(template)
        await self.session.commit()

    # ── Clone ──────────────────────────────────────────────────────────────

    async def clone(
        self, template_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> ClonedTrackerOut:
        """Create a tracker owned by `user_id` and copy every template field."""
        template = await self.get(template_id)

        tracker = Tracker(
            user_id=user_id,
            category_id=template.category_id,
            source_template_id=template.id,
            name=template.name,
            description=template.description,
            icon=template.icon,
            color=template.color,
        )
        await self.trackers.add(tracker)
        # Need the tracker.id to populate FKs on the new fields.
        await self.session.flush()

        cloned_fields = [
            TrackerField(
                tracker_id=tracker.id,
                field_name=src.field_name,
                field_type=src.field_type,
                required=src.required,
                options_json=dict(src.options_json or {}),
                display_order=src.display_order,
            )
            for src in template.fields
        ]
        await self.tracker_fields.bulk_create(cloned_fields)

        await self.session.commit()
        await self.session.refresh(tracker)

        return ClonedTrackerOut(
            id=tracker.id,
            user_id=tracker.user_id,
            source_template_id=tracker.source_template_id,
            category_id=tracker.category_id,
            name=tracker.name,
            description=tracker.description,
            icon=tracker.icon,
            color=tracker.color,
            is_favorite=tracker.is_favorite,
            is_archived=tracker.is_archived,
            created_at=tracker.created_at,
            field_count=len(cloned_fields),
        )

    # ── Internals ──────────────────────────────────────────────────────────

    @staticmethod
    def _build_field(payload: TemplateFieldInput) -> TrackerTemplateField:
        return TrackerTemplateField(
            field_name=payload.field_name,
            field_type=payload.field_type,
            required=payload.required,
            options_json=dict(payload.options_json or {}),
            display_order=payload.display_order,
        )

    async def _validate_category(self, category_id: uuid.UUID | None) -> None:
        if category_id is None:
            return
        if await self.categories.get(category_id) is None:
            raise ValidationError(
                "Referenced category does not exist.",
                details={"category_id": str(category_id)},
            )
