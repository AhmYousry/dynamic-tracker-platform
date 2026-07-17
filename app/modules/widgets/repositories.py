"""Dashboard-widget repository — owner-scoped."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from app.modules.widgets.models import DashboardWidget
from app.shared.repository import BaseRepository


class DashboardWidgetRepository(BaseRepository[DashboardWidget]):
    model = DashboardWidget

    async def get_owned(
        self, widget_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> DashboardWidget | None:
        stmt = (
            select(DashboardWidget)
            .where(DashboardWidget.id == widget_id)
            .where(DashboardWidget.user_id == user_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(self, *, user_id: uuid.UUID) -> list[DashboardWidget]:
        stmt = (
            select(DashboardWidget)
            .where(DashboardWidget.user_id == user_id)
            .order_by(DashboardWidget.position.asc(), DashboardWidget.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def next_position(self, *, user_id: uuid.UUID) -> int:
        stmt = select(func.coalesce(func.max(DashboardWidget.position), -1)).where(
            DashboardWidget.user_id == user_id
        )
        current_max = int((await self.session.execute(stmt)).scalar_one())
        return current_max + 1
