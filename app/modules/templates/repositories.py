"""Template + template-field repositories."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.templates.models import TrackerTemplate, TrackerTemplateField
from app.shared.query import parse_sort
from app.shared.repository import BaseRepository

_TEMPLATE_SORTS = {
    "name": TrackerTemplate.name,
    "created_at": TrackerTemplate.created_at,
}


class TrackerTemplateRepository(BaseRepository[TrackerTemplate]):
    model = TrackerTemplate

    async def get_with_fields(self, template_id: uuid.UUID) -> TrackerTemplate | None:
        stmt = (
            select(TrackerTemplate)
            .where(TrackerTemplate.id == template_id)
            .options(selectinload(TrackerTemplate.fields))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def search(
        self,
        *,
        category_id: uuid.UUID | None,
        search: str | None,
        is_public: bool | None,
        sort: str | None = None,
        offset: int,
        limit: int,
    ) -> tuple[list[TrackerTemplate], int]:
        """Browse + filter + search + paginate.

        Returns (page_items, total_count). `is_public=None` matches both
        public and private templates (used by admin listings).
        """
        conditions = []
        if category_id is not None:
            conditions.append(TrackerTemplate.category_id == category_id)
        if is_public is not None:
            conditions.append(TrackerTemplate.is_public.is_(is_public))
        if search:
            pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    TrackerTemplate.name.ilike(pattern),
                    TrackerTemplate.description.ilike(pattern),
                )
            )

        base = select(TrackerTemplate)
        if conditions:
            base = base.where(*conditions)

        # Total — separate query so we don't pull every row to count.
        count_stmt = select(func.count()).select_from(base.subquery())
        total = int((await self.session.execute(count_stmt)).scalar_one())

        order_by = parse_sort(
            sort,
            allowed=_TEMPLATE_SORTS,
            default="name",
            tiebreaker=TrackerTemplate.id,
        )
        page_stmt = (
            base.order_by(*order_by)
            .offset(offset)
            .limit(limit)
            .options(selectinload(TrackerTemplate.fields))
        )
        items = list((await self.session.execute(page_stmt)).scalars().all())
        return items, total


class TrackerTemplateFieldRepository:
    """Direct access to template fields for bulk operations (e.g. replace-all)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_template(
        self, template_id: uuid.UUID
    ) -> list[TrackerTemplateField]:
        stmt = (
            select(TrackerTemplateField)
            .where(TrackerTemplateField.template_id == template_id)
            .order_by(TrackerTemplateField.display_order.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())
