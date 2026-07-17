"""Analytics repository — SQL aggregation over entries + entry values.

Every method is scoped to a (tracker_id, field_id) and a half-open UTC datetime
range [start_dt, end_dt). Aggregation happens in PostgreSQL (date_trunc /
extract / conditional sums) so large histories don't get pulled into Python.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.entries.models import TrackerEntry, TrackerEntryValue


class AnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ── shared building blocks ────────────────────────────────────────────

    def _base_conditions(
        self, tracker_id: uuid.UUID, field_id: uuid.UUID, lo: datetime, hi: datetime
    ):
        return [
            TrackerEntry.tracker_id == tracker_id,
            TrackerEntryValue.field_id == field_id,
            TrackerEntry.created_at >= lo,
            TrackerEntry.created_at < hi,
        ]

    # ── number ────────────────────────────────────────────────────────────

    async def number_summary(
        self, *, tracker_id: uuid.UUID, field_id: uuid.UUID, lo: datetime, hi: datetime
    ) -> dict[str, Decimal | int | None]:
        col = TrackerEntryValue.value_number
        stmt = (
            select(
                func.avg(col),
                func.min(col),
                func.max(col),
                func.coalesce(func.sum(col), 0),
                func.count(col),
            )
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
        )
        avg, mn, mx, total, count = (await self.session.execute(stmt)).one()
        return {"average": avg, "minimum": mn, "maximum": mx, "total": total, "count": count}

    async def number_trend(
        self,
        *,
        tracker_id: uuid.UUID,
        field_id: uuid.UUID,
        lo: datetime,
        hi: datetime,
        unit: str,
    ) -> dict[date, tuple[Decimal | None, int]]:
        bucket = func.date_trunc(unit, TrackerEntry.created_at).label("bucket")
        col = TrackerEntryValue.value_number
        stmt = (
            select(bucket, func.avg(col), func.count(col))
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
            .group_by(bucket)
        )
        rows = (await self.session.execute(stmt)).all()
        return {row[0].date(): (row[1], row[2]) for row in rows}

    # ── boolean ───────────────────────────────────────────────────────────

    async def boolean_distribution(
        self, *, tracker_id: uuid.UUID, field_id: uuid.UUID, lo: datetime, hi: datetime
    ) -> tuple[int, int]:
        col = TrackerEntryValue.value_boolean
        true_sum = func.coalesce(func.sum(cast(col, Integer)), 0)
        false_sum = func.coalesce(
            func.sum(cast(col.is_(False), Integer)), 0
        )
        stmt = (
            select(true_sum, false_sum)
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
        )
        true_count, false_count = (await self.session.execute(stmt)).one()
        return int(true_count), int(false_count)

    async def boolean_trend(
        self,
        *,
        tracker_id: uuid.UUID,
        field_id: uuid.UUID,
        lo: datetime,
        hi: datetime,
        unit: str,
    ) -> dict[date, tuple[int, int]]:
        bucket = func.date_trunc(unit, TrackerEntry.created_at).label("bucket")
        col = TrackerEntryValue.value_boolean
        true_sum = func.coalesce(func.sum(cast(col, Integer)), 0)
        false_sum = func.coalesce(func.sum(cast(col.is_(False), Integer)), 0)
        stmt = (
            select(bucket, true_sum, false_sum)
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
            .group_by(bucket)
        )
        rows = (await self.session.execute(stmt)).all()
        return {row[0].date(): (int(row[1]), int(row[2])) for row in rows}

    # ── date (timeline) ───────────────────────────────────────────────────

    async def date_timeline(
        self,
        *,
        tracker_id: uuid.UUID,
        field_id: uuid.UUID,
        lo: datetime,
        hi: datetime,
        unit: str,
    ) -> tuple[dict[date, int], date | None, date | None]:
        col = TrackerEntryValue.value_date
        # Cast date → timestamp so date_trunc resolves; .date() back in Python.
        bucket = func.date_trunc(unit, cast(col, DateTime)).label("bucket")
        # counts grouped by truncated value_date
        group_stmt = (
            select(bucket, func.count(col))
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
            .group_by(bucket)
        )
        rows = (await self.session.execute(group_stmt)).all()
        counts = {row[0].date(): int(row[1]) for row in rows}

        bounds_stmt = (
            select(func.min(col), func.max(col))
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
        )
        earliest, latest = (await self.session.execute(bounds_stmt)).one()
        return counts, earliest, latest

    # ── time (heatmap) ────────────────────────────────────────────────────

    async def time_heatmap(
        self, *, tracker_id: uuid.UUID, field_id: uuid.UUID, lo: datetime, hi: datetime
    ) -> list[tuple[int, int, int]]:
        """Returns (pg_dow, hour, count). pg_dow: 0=Sunday … 6=Saturday."""
        col = TrackerEntryValue.value_time
        dow = cast(func.extract("dow", TrackerEntry.created_at), Integer).label("dow")
        hour = cast(func.extract("hour", col), Integer).label("hour")
        stmt = (
            select(dow, hour, func.count())
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
            .group_by(dow, hour)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(int(r[0]), int(r[1]), int(r[2])) for r in rows]

    # ── category (text / single_choice) ───────────────────────────────────

    async def category_distribution(
        self,
        *,
        tracker_id: uuid.UUID,
        field_id: uuid.UUID,
        lo: datetime,
        hi: datetime,
        limit: int = 50,
    ) -> list[tuple[str, int]]:
        col = TrackerEntryValue.value_text
        stmt = (
            select(col, func.count())
            .select_from(TrackerEntry)
            .join(TrackerEntryValue, TrackerEntryValue.entry_id == TrackerEntry.id)
            .where(*self._base_conditions(tracker_id, field_id, lo, hi))
            .where(col.is_not(None))
            .group_by(col)
            .order_by(func.count().desc())
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(str(r[0]), int(r[1])) for r in rows]

    # ── overview helpers ──────────────────────────────────────────────────

    async def entry_count(
        self, *, tracker_id: uuid.UUID, lo: datetime, hi: datetime
    ) -> int:
        stmt = (
            select(func.count(TrackerEntry.id))
            .where(TrackerEntry.tracker_id == tracker_id)
            .where(TrackerEntry.created_at >= lo)
            .where(TrackerEntry.created_at < hi)
        )
        return int((await self.session.execute(stmt)).scalar_one())

    async def entries_trend(
        self, *, tracker_id: uuid.UUID, lo: datetime, hi: datetime, unit: str
    ) -> dict[date, int]:
        bucket = func.date_trunc(unit, TrackerEntry.created_at).label("bucket")
        stmt = (
            select(bucket, func.count(TrackerEntry.id))
            .where(TrackerEntry.tracker_id == tracker_id)
            .where(TrackerEntry.created_at >= lo)
            .where(TrackerEntry.created_at < hi)
            .group_by(bucket)
        )
        rows = (await self.session.execute(stmt)).all()
        return {row[0].date(): int(row[1]) for row in rows}
