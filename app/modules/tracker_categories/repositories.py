"""Template-category repository."""

from __future__ import annotations

from sqlalchemy import select

from app.modules.tracker_categories.models import TemplateCategory
from app.shared.query import parse_sort
from app.shared.repository import BaseRepository

# Categories only carry id/name/icon — name is the one meaningful sort key.
_CATEGORY_SORTS = {"name": TemplateCategory.name}


class TemplateCategoryRepository(BaseRepository[TemplateCategory]):
    model = TemplateCategory

    async def get_by_name(self, name: str) -> TemplateCategory | None:
        stmt = select(TemplateCategory).where(TemplateCategory.name == name)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_all(self, *, sort: str | None = None) -> list[TemplateCategory]:
        order_by = parse_sort(
            sort,
            allowed=_CATEGORY_SORTS,
            default="name",
            tiebreaker=TemplateCategory.id,
        )
        stmt = select(TemplateCategory).order_by(*order_by)
        return list((await self.session.execute(stmt)).scalars().all())
