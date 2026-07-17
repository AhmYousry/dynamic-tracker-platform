"""Analytics response schemas — a discriminated union keyed by `kind`."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from app.database.enums import FieldType
from app.modules.analytics.range import AnalyticsView
from app.shared.schemas import APIModel


# ── Number ───────────────────────────────────────────────────────────────────


class TrendPoint(APIModel):
    bucket: date
    value: float | None
    count: int


class Growth(APIModel):
    first: float | None
    last: float | None
    change: float | None
    change_pct: float | None
    direction: Literal["up", "down", "flat", "n/a"]


class NumberAnalytics(APIModel):
    kind: Literal["number"] = "number"
    count: int
    average: float | None
    minimum: float | None
    maximum: float | None
    total: float
    trend: list[TrendPoint]
    growth: Growth


# ── Boolean ──────────────────────────────────────────────────────────────────


class BooleanTrendPoint(APIModel):
    bucket: date
    true_count: int
    false_count: int
    true_percentage: float


class BooleanAnalytics(APIModel):
    kind: Literal["boolean"] = "boolean"
    total: int
    true_count: int
    false_count: int
    true_percentage: float
    false_percentage: float
    trend: list[BooleanTrendPoint]


# ── Date (timeline) ──────────────────────────────────────────────────────────


class TimelinePoint(APIModel):
    bucket: date
    count: int


class DateAnalytics(APIModel):
    kind: Literal["date"] = "date"
    count: int
    earliest: date | None
    latest: date | None
    span_days: int | None
    timeline: list[TimelinePoint]


# ── Time (heatmap) ───────────────────────────────────────────────────────────


class HeatmapCell(APIModel):
    weekday: int = Field(..., ge=0, le=6, description="0=Monday … 6=Sunday")
    hour: int = Field(..., ge=0, le=23)
    count: int


class HourCount(APIModel):
    hour: int
    count: int


class TimeAnalytics(APIModel):
    kind: Literal["time"] = "time"
    count: int
    heatmap: list[HeatmapCell]
    by_hour: list[HourCount]
    peak: HeatmapCell | None


# ── Category (text / select bonus) ───────────────────────────────────────────


class CategoryCount(APIModel):
    value: str
    count: int
    percentage: float


class CategoryAnalytics(APIModel):
    kind: Literal["category"] = "category"
    count: int
    distribution: list[CategoryCount]


AnalyticsResult = Annotated[
    NumberAnalytics
    | BooleanAnalytics
    | DateAnalytics
    | TimeAnalytics
    | CategoryAnalytics,
    Field(discriminator="kind"),
]


# ── Envelope ─────────────────────────────────────────────────────────────────


class FieldAnalyticsResponse(APIModel):
    tracker_id: uuid.UUID
    field_id: uuid.UUID
    field_name: str
    field_type: FieldType
    view: AnalyticsView
    bucket_unit: str
    start_date: date
    end_date: date
    result: AnalyticsResult


# ── Overview ─────────────────────────────────────────────────────────────────


class FieldSummary(APIModel):
    field_id: uuid.UUID
    field_name: str
    field_type: FieldType
    kind: str
    # A compact, type-appropriate headline (e.g. {"average": 4.2} or
    # {"true_percentage": 60.0}). Shape depends on `kind`.
    summary: dict


class OverviewResponse(APIModel):
    tracker_id: uuid.UUID
    view: AnalyticsView
    bucket_unit: str
    start_date: date
    end_date: date
    total_entries: int
    entries_trend: list[TimelinePoint]
    fields: list[FieldSummary]
