"""Dashboard-widget service — add / configure / reorder / remove.

Widget configs are validated through the registry, and any tracker/goal they
reference is ownership-checked so a widget can't point at someone else's data.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.goals.repositories import GoalRepository
from app.modules.trackers.repositories import TrackerRepository
from app.modules.widgets.models import DashboardWidget
from app.modules.widgets.repositories import DashboardWidgetRepository
from app.modules.widgets.schemas import WidgetCreate, WidgetConfigure
from app.modules.widgets.widget_types import WidgetConfig, validate_config
from app.shared.exceptions import NotFoundError, ValidationError


class WidgetService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = DashboardWidgetRepository(session)
        self.trackers = TrackerRepository(session)
        self.goals = GoalRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────

    async def list(self, *, user_id: uuid.UUID) -> list[DashboardWidget]:
        return await self.repo.list_for_user(user_id=user_id)

    async def get(self, widget_id: uuid.UUID, *, user_id: uuid.UUID) -> DashboardWidget:
        widget = await self.repo.get_owned(widget_id, user_id=user_id)
        if widget is None:
            raise NotFoundError("Widget not found.")
        return widget

    # ── Add / configure / remove ──────────────────────────────────────────

    async def add(self, payload: WidgetCreate, *, user_id: uuid.UUID) -> DashboardWidget:
        config = validate_config(payload.widget_type, payload.configuration_json)
        await self._check_references(config, user_id=user_id)

        position = (
            payload.position
            if payload.position is not None
            else await self.repo.next_position(user_id=user_id)
        )
        widget = DashboardWidget(
            user_id=user_id,
            widget_type=payload.widget_type,
            position=position,
            configuration_json=config.model_dump(mode="json"),
        )
        await self.repo.add(widget)
        await self.session.commit()
        await self.session.refresh(widget)
        return widget

    async def configure(
        self, widget_id: uuid.UUID, payload: WidgetConfigure, *, user_id: uuid.UUID
    ) -> DashboardWidget:
        widget = await self.get(widget_id, user_id=user_id)
        config = validate_config(widget.widget_type, payload.configuration_json)
        await self._check_references(config, user_id=user_id)

        widget.configuration_json = config.model_dump(mode="json")
        await self.session.commit()
        await self.session.refresh(widget)
        return widget

    async def remove(self, widget_id: uuid.UUID, *, user_id: uuid.UUID) -> None:
        widget = await self.get(widget_id, user_id=user_id)
        await self.repo.delete(widget)
        await self.session.commit()

    # ── Reorder ───────────────────────────────────────────────────────────

    async def reorder(
        self, ordered_ids: list[uuid.UUID], *, user_id: uuid.UUID
    ) -> list[DashboardWidget]:
        widgets = await self.repo.list_for_user(user_id=user_id)
        by_id = {w.id: w for w in widgets}

        # The request must be a complete, duplicate-free permutation of the
        # user's widgets — anything else is a client bug we surface clearly.
        if len(set(ordered_ids)) != len(ordered_ids):
            raise ValidationError("ordered_ids contains duplicates.")
        if set(ordered_ids) != set(by_id):
            raise ValidationError(
                "ordered_ids must list exactly the current widgets.",
                details={"expected_ids": [str(i) for i in by_id]},
            )

        for index, widget_id in enumerate(ordered_ids):
            by_id[widget_id].position = index

        await self.session.commit()
        return await self.repo.list_for_user(user_id=user_id)

    # ── Internals ─────────────────────────────────────────────────────────

    async def _check_references(
        self, config: WidgetConfig, *, user_id: uuid.UUID
    ) -> None:
        for tracker_id in config.tracker_refs():
            if await self.trackers.get_owned(tracker_id, user_id=user_id) is None:
                raise ValidationError(
                    "Referenced tracker does not exist or is not yours.",
                    details={"tracker_id": str(tracker_id)},
                )
        for goal_id in config.goal_refs():
            if await self.goals.get_owned(goal_id, user_id=user_id) is None:
                raise ValidationError(
                    "Referenced goal does not exist or is not yours.",
                    details={"goal_id": str(goal_id)},
                )
