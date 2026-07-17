"""Template-category service."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tracker_categories.models import TemplateCategory
from app.modules.tracker_categories.repositories import TemplateCategoryRepository
from app.modules.tracker_categories.schemas import CategoryCreate, CategoryUpdate
from app.shared.exceptions import ConflictError, NotFoundError


class TemplateCategoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = TemplateCategoryRepository(session)

    async def list_all(self, *, sort: str | None = None) -> list[TemplateCategory]:
        return await self.repo.list_all(sort=sort)

    async def get(self, category_id: uuid.UUID) -> TemplateCategory:
        category = await self.repo.get(category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        return category

    async def create(self, payload: CategoryCreate) -> TemplateCategory:
        if await self.repo.get_by_name(payload.name) is not None:
            raise ConflictError("A category with that name already exists.")
        category = TemplateCategory(name=payload.name, icon=payload.icon)
        await self.repo.add(category)
        await self.session.commit()
        await self.session.refresh(category)
        return category

    async def update(
        self, category_id: uuid.UUID, payload: CategoryUpdate
    ) -> TemplateCategory:
        category = await self.get(category_id)
        values = payload.model_dump(exclude_unset=True)

        new_name = values.get("name")
        if new_name and new_name != category.name:
            if await self.repo.get_by_name(new_name) is not None:
                raise ConflictError("A category with that name already exists.")

        await self.repo.update(category, values)
        await self.session.commit()
        await self.session.refresh(category)
        return category

    async def delete(self, category_id: uuid.UUID) -> None:
        category = await self.get(category_id)
        await self.repo.delete(category)
        await self.session.commit()
