"""Analytics service — dispatches by field type and shapes results.

Reusable: the per-type compute methods take a tracker id + resolved range and
return typed analytics objects, so they can be called from the field endpoint,
the overview, or future export jobs.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.enums import FieldType
from app.modules.analytics.range import (
    AnalyticsView,
    ResolvedRange,
    enumerate_buckets,
    resolve_range,
)
from app.modules.analytics.repositories import AnalyticsRepository
from app.modules.analytics.schemas import (
    BooleanAnalytics,
    BooleanTrendPoint,
    CategoryAnalytics,
    CategoryCount,
    DateAnalytics,
    FieldAnalyticsResponse,
    FieldSummary,
    Growth,
    HeatmapCell,
    HourCount,
    NumberAnalytics,
    OverviewResponse,
    TimeAnalytics,
    TimelinePoint,
    TrendPoint,
)
from app.modules.trackers.models import Tracker, TrackerField
from app.modules.trackers.repositories import TrackerRepository
from app.shared.exceptions import NotFoundError, ValidationError

_NUMBER_TYPES = {FieldType.NUMBER, FieldType.SCALE, FieldType.DURATION}
_CATEGORY_TYPES = {FieldType.TEXT, FieldType.SINGLE_CHOICE, FieldType.MULTI_CHOICE}

AnalyticsResultT = (
    NumberAnalytics | BooleanAnalytics | DateAnalytics | TimeAnalytics | CategoryAnalytics
)


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


def _f(value: Decimal | int | float | None) -> float | None:
    return None if value is None else float(value)


def _pct(part: int, whole: int) -> float:
    return round(part / whole * 100, 2) if whole else 0.0


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AnalyticsRepository(session)
        self.trackers = TrackerRepository(session)

    # ── Field analytics ───────────────────────────────────────────────────

    async def field_analytics(
        self,
        *,
        tracker_id: uuid.UUID,
        field_id: uuid.UUID,
        user_id: uuid.UUID,
        view: AnalyticsView,
        start: date | None,
        end: date | None,
    ) -> FieldAnalyticsResponse:
        tracker = await self._owned_tracker(tracker_id, user_id=user_id)
        field = self._field(tracker, field_id)
        rr = resolve_range(view, start=start, end=end, today=_utc_today())

        result = await self._compute(tracker_id, field, rr)
        return FieldAnalyticsResponse(
            tracker_id=tracker_id,
            field_id=field.id,
            field_name=field.field_name,
            field_type=field.field_type,
            view=view,
            bucket_unit=rr.unit,
            start_date=rr.start,
            end_date=rr.end,
            result=result,
        )

    async def _compute(
        self, tracker_id: uuid.UUID, field: TrackerField, rr: ResolvedRange
    ) -> AnalyticsResultT:
        ft = field.field_type
        if ft in _NUMBER_TYPES:
            return await self._number(tracker_id, field.id, rr)
        if ft is FieldType.BOOLEAN:
            return await self._boolean(tracker_id, field.id, rr)
        if ft is FieldType.DATE:
            return await self._date(tracker_id, field.id, rr)
        if ft is FieldType.TIME:
            return await self._time(tracker_id, field.id, rr)
        if ft in _CATEGORY_TYPES:
            return await self._category(tracker_id, field.id, rr)
        raise ValidationError(f"Analytics not supported for field type '{ft.value}'.")

    # ── Number ────────────────────────────────────────────────────────────

    async def _number(
        self, tracker_id: uuid.UUID, field_id: uuid.UUID, rr: ResolvedRange
    ) -> NumberAnalytics:
        lo, hi = rr.to_utc_datetime_range()
        summary = await self.repo.number_summary(
            tracker_id=tracker_id, field_id=field_id, lo=lo, hi=hi
        )
        raw_trend = await self.repo.number_trend(
            tracker_id=tracker_id, field_id=field_id, lo=lo, hi=hi, unit=rr.unit
        )

        trend = [
            TrendPoint(
                bucket=bucket,
                value=_f(raw_trend.get(bucket, (None, 0))[0]),
                count=raw_trend.get(bucket, (None, 0))[1],
            )
            for bucket in enumerate_buckets(rr.unit, rr.start, rr.end)
        ]

        # Growth = first vs last bucket that actually has a value.
        valued = [p for p in trend if p.value is not None]
        growth = self._growth(
            valued[0].value if valued else None,
            valued[-1].value if valued else None,
        )

        return NumberAnalytics(
            count=int(summary["count"] or 0),
            average=_f(summary["average"]),
            minimum=_f(summary["minimum"]),
            maximum=_f(summary["maximum"]),
            total=_f(summary["total"]) or 0.0,
            trend=trend,
            growth=growth,
        )

    @staticmethod
    def _growth(first: float | None, last: float | None) -> Growth:
        if first is None or last is None:
            return Growth(first=first, last=last, change=None, change_pct=None, direction="n/a")
        change = round(last - first, 4)
        change_pct = round((change / abs(first) * 100), 2) if first != 0 else None
        if change > 0:
            direction = "up"
        elif change < 0:
            direction = "down"
        else:
            direction = "flat"
        return Growth(
            first=first, last=last, change=change, change_pct=change_pct, direction=direction
        )

    # ── Boolean ───────────────────────────────────────────────────────────

    async def _boolean(
        self, tracker_id: uuid.UUID, field_id: uuid.UUID, rr: ResolvedRange
    ) -> BooleanAnalytics:
        lo, hi = rr.to_utc_datetime_range()
        true_count, false_count = await self.repo.boolean_distribution(
            tracker_id=tracker_id, field_id=field_id, lo=lo, hi=hi
        )
        total = true_count + false_count
        raw_trend = await self.repo.boolean_trend(
            tracker_id=tracker_id, field_id=field_id, lo=lo, hi=hi, unit=rr.unit
        )

        trend = []
        for bucket in enumerate_buckets(rr.unit, rr.start, rr.end):
            t, f = raw_trend.get(bucket, (0, 0))
            trend.append(
                BooleanTrendPoint(
                    bucket=bucket,
                    true_count=t,
                    false_count=f,
                    true_percentage=_pct(t, t + f),
                )
            )

        return BooleanAnalytics(
            total=total,
            true_count=true_count,
            false_count=false_count,
            true_percentage=_pct(true_count, total),
            false_percentage=_pct(false_count, total),
            trend=trend,
        )

    # ── Date (timeline) ───────────────────────────────────────────────────

    async def _date(
        self, tracker_id: uuid.UUID, field_id: uuid.UUID, rr: ResolvedRange
    ) -> DateAnalytics:
        lo, hi = rr.to_utc_datetime_range()
        counts, earliest, latest = await self.repo.date_timeline(
            tracker_id=tracker_id, field_id=field_id, lo=lo, hi=hi, unit=rr.unit
        )
        total = sum(counts.values())
        span = (latest - earliest).days if earliest and latest else None
        # Timeline buckets are over the recorded value_date, which may fall
        # outside the request window — present whatever buckets exist, sorted.
        timeline = [
            TimelinePoint(bucket=bucket, count=count)
            for bucket, count in sorted(counts.items())
        ]
        return DateAnalytics(
            count=total,
            earliest=earliest,
            latest=latest,
            span_days=span,
            timeline=timeline,
        )

    # ── Time (heatmap) ────────────────────────────────────────────────────

    async def _time(
        self, tracker_id: uuid.UUID, field_id: uuid.UUID, rr: ResolvedRange
    ) -> TimeAnalytics:
        lo, hi = rr.to_utc_datetime_range()
        rows = await self.repo.time_heatmap(
            tracker_id=tracker_id, field_id=field_id, lo=lo, hi=hi
        )

        cells: list[HeatmapCell] = []
        by_hour: dict[int, int] = {h: 0 for h in range(24)}
        peak: HeatmapCell | None = None
        total = 0
        for pg_dow, hour, count in rows:
            weekday = (pg_dow + 6) % 7  # PG 0=Sun → 0=Mon
            cell = HeatmapCell(weekday=weekday, hour=hour, count=count)
            cells.append(cell)
            by_hour[hour] += count
            total += count
            if peak is None or count > peak.count:
                peak = cell

        return TimeAnalytics(
            count=total,
            heatmap=sorted(cells, key=lambda c: (c.weekday, c.hour)),
            by_hour=[HourCount(hour=h, count=by_hour[h]) for h in range(24)],
            peak=peak,
        )

    # ── Category ──────────────────────────────────────────────────────────

    async def _category(
        self, tracker_id: uuid.UUID, field_id: uuid.UUID, rr: ResolvedRange
    ) -> CategoryAnalytics:
        lo, hi = rr.to_utc_datetime_range()
        rows = await self.repo.category_distribution(
            tracker_id=tracker_id, field_id=field_id, lo=lo, hi=hi
        )
        total = sum(c for _, c in rows)
        return CategoryAnalytics(
            count=total,
            distribution=[
                CategoryCount(value=value, count=count, percentage=_pct(count, total))
                for value, count in rows
            ],
        )

    # ── Overview ──────────────────────────────────────────────────────────

    async def overview(
        self,
        *,
        tracker_id: uuid.UUID,
        user_id: uuid.UUID,
        view: AnalyticsView,
        start: date | None,
        end: date | None,
    ) -> OverviewResponse:
        tracker = await self._owned_tracker(tracker_id, user_id=user_id)
        rr = resolve_range(view, start=start, end=end, today=_utc_today())
        lo, hi = rr.to_utc_datetime_range()

        total = await self.repo.entry_count(tracker_id=tracker_id, lo=lo, hi=hi)
        raw = await self.repo.entries_trend(
            tracker_id=tracker_id, lo=lo, hi=hi, unit=rr.unit
        )
        entries_trend = [
            TimelinePoint(bucket=bucket, count=raw.get(bucket, 0))
            for bucket in enumerate_buckets(rr.unit, rr.start, rr.end)
        ]

        fields = [
            await self._field_summary(tracker_id, field, rr) for field in tracker.fields
        ]

        return OverviewResponse(
            tracker_id=tracker_id,
            view=view,
            bucket_unit=rr.unit,
            start_date=rr.start,
            end_date=rr.end,
            total_entries=total,
            entries_trend=entries_trend,
            fields=fields,
        )

    async def _field_summary(
        self, tracker_id: uuid.UUID, field: TrackerField, rr: ResolvedRange
    ) -> FieldSummary:
        result = await self._compute(tracker_id, field, rr)
        summary = self._headline(result)
        return FieldSummary(
            field_id=field.id,
            field_name=field.field_name,
            field_type=field.field_type,
            kind=result.kind,
            summary=summary,
        )

    @staticmethod
    def _headline(result: AnalyticsResultT) -> dict:
        if isinstance(result, NumberAnalytics):
            return {"average": result.average, "min": result.minimum, "max": result.maximum, "count": result.count}
        if isinstance(result, BooleanAnalytics):
            return {"true_percentage": result.true_percentage, "total": result.total}
        if isinstance(result, DateAnalytics):
            return {"count": result.count, "earliest": result.earliest, "latest": result.latest}
        if isinstance(result, TimeAnalytics):
            peak = result.peak
            return {"count": result.count, "peak": peak.model_dump() if peak else None}
        # category
        top = result.distribution[0] if result.distribution else None
        return {"count": result.count, "top": top.model_dump() if top else None}

    # ── helpers ───────────────────────────────────────────────────────────

    async def _owned_tracker(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> Tracker:
        tracker = await self.trackers.get_owned(tracker_id, user_id=user_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        return tracker

    @staticmethod
    def _field(tracker: Tracker, field_id: uuid.UUID) -> TrackerField:
        field = next((f for f in tracker.fields if f.id == field_id), None)
        if field is None:
            raise NotFoundError("Field not found on this tracker.")
        return field
