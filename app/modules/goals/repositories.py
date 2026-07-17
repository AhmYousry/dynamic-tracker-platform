"""Goal repository — owner-scoped CRUD + entry aggregation queries.

Goals are owner-scoped transitively through their tracker, so every read joins
`trackers` and filters on `trackers.user_id`.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.sql.elements import ColumnElement

from app.modules.entries.models import TrackerEntry, TrackerEntryValue
from app.modules.goals.models import Goal, GoalAggregation
from app.modules.trackers.models import Tracker
from app.shared.repository import BaseRepository


def _agg_expr(aggregation: GoalAggregation) -> ColumnElement:
    """SQL aggregate over `tracker_entry_values.value_number`."""
    col = TrackerEntryValue.value_number
    return {
        GoalAggregation.SUM: func.coalesce(func.sum(col), 0),
        GoalAggregation.AVERAGE: func.avg(col),
        GoalAggregation.MIN: func.min(col),
        GoalAggregation.MAX: func.max(col),
        GoalAggregation.COUNT: func.count(TrackerEntryValue.id),
    }[aggregation]


class GoalRepository(BaseRepository[Goal]):
    model = Goal

    async def get_owned(self, goal_id: uuid.UUID, *, user_id: uuid.UUID) -> Goal | None:
        stmt = (
            select(Goal)
            .join(Tracker, Tracker.id == Goal.tracker_id)
            .where(Goal.id == goal_id)
            .where(Tracker.user_id == user_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_tracker(self, *, tracker_id: uuid.UUID) -> list[Goal]:
        stmt = (
            select(Goal)
            .where(Goal.tracker_id == tracker_id)
            .order_by(Goal.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    # ── Aggregation over a single window ──────────────────────────────────

    async def aggregate_window(
        self,
        *,
        tracker_id: uuid.UUID,
        field_id: uuid.UUID | None,
        aggregation: GoalAggregation,
        start_dt: datetime,
        end_dt: datetime,
    ) -> Decimal | int | None:
        """Aggregate value over [start_dt, end_dt). None if no data (avg/min/max)."""
        if aggregation is GoalAggregation.COUNT and field_id is None:
            stmt = (
                select(func.count(TrackerEntry.id))
                .where(TrackerEntry.tracker_id == tracker_id)
                .where(TrackerEntry.created_at >= start_dt)
                .where(TrackerEntry.created_at < end_dt)
            )
            return (await self.session.execute(stmt)).scalar_one()

        stmt = (
            select(_agg_expr(aggregation))
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(TrackerEntry.tracker_id == tracker_id)
            .where(TrackerEntryValue.field_id == field_id)
            .where(TrackerEntry.created_at >= start_dt)
            .where(TrackerEntry.created_at < end_dt)
        )
        return (await self.session.execute(stmt)).scalar()

    # ── Aggregation grouped into period buckets ───────────────────────────

    async def aggregate_buckets(
        self,
        *,
        tracker_id: uuid.UUID,
        field_id: uuid.UUID | None,
        aggregation: GoalAggregation,
        trunc_unit: str,
        start_dt: datetime,
        end_dt: datetime,
    ) -> dict[date, Decimal | int | None]:
        """Aggregate per `date_trunc(trunc_unit, created_at)` bucket.

        Returns {bucket_start_date: value}. Empty buckets are simply absent.
        """
        bucket = func.date_trunc(trunc_unit, TrackerEntry.created_at).label("bucket")

        if aggregation is GoalAggregation.COUNT and field_id is None:
            stmt = (
                select(bucket, func.count(TrackerEntry.id))
                .where(TrackerEntry.tracker_id == tracker_id)
                .where(TrackerEntry.created_at >= start_dt)
                .where(TrackerEntry.created_at < end_dt)
                .group_by(bucket)
            )
        else:
            stmt = (
                select(bucket, _agg_expr(aggregation))
                .select_from(TrackerEntry)
                .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
                .where(TrackerEntry.tracker_id == tracker_id)
                .where(TrackerEntryValue.field_id == field_id)
                .where(TrackerEntry.created_at >= start_dt)
                .where(TrackerEntry.created_at < end_dt)
                .group_by(bucket)
            )

        rows = (await self.session.execute(stmt)).all()
        return {row[0].date(): row[1] for row in rows}
