"""Pydantic schemas for goals, progress and statistics."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import Field, model_validator

from app.modules.goals.models import GoalAggregation, GoalPeriod
from app.shared.schemas import APIModel


class GoalCreate(APIModel):
    field_id: uuid.UUID | None = Field(
        None, description="Field to measure. Required unless aggregation=count."
    )
    aggregation: GoalAggregation = GoalAggregation.COUNT
    target_value: float = Field(..., gt=0, description="Must be positive")
    target_type: GoalPeriod
    start_date: date
    end_date: date | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def _validate(self) -> "GoalCreate":
        # field/aggregation coherence
        if self.aggregation is not GoalAggregation.COUNT and self.field_id is None:
            raise ValueError(
                f"aggregation='{self.aggregation.value}' requires a field_id."
            )
        # date coherence
        if self.target_type is GoalPeriod.CUSTOM and self.end_date is None:
            raise ValueError("A custom goal requires an end_date.")
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date.")
        return self


class GoalUpdate(APIModel):
    field_id: uuid.UUID | None = None
    aggregation: GoalAggregation | None = None
    target_value: float | None = Field(None, gt=0)
    target_type: GoalPeriod | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None


class GoalOut(APIModel):
    id: uuid.UUID
    tracker_id: uuid.UUID
    field_id: uuid.UUID | None
    aggregation: GoalAggregation
    target_value: float
    target_type: GoalPeriod
    start_date: date
    end_date: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class GoalProgressOut(APIModel):
    goal_id: uuid.UUID
    target_type: GoalPeriod
    aggregation: GoalAggregation
    period_start: date
    period_end: date
    target_value: float
    current_value: float | None
    percentage: float = Field(..., description="current/target * 100 (uncapped)")
    is_achieved: bool
    remaining: float = Field(..., description="max(target - current, 0)")


class GoalStatisticsOut(APIModel):
    goal_id: uuid.UUID
    target_type: GoalPeriod
    aggregation: GoalAggregation
    range_start: date
    range_end: date
    total_periods: int
    periods_achieved: int
    success_rate: float = Field(..., description="periods_achieved / total_periods * 100")
    current_streak: int = Field(..., description="Consecutive achieved periods up to now")
    longest_streak: int
    best_value: float | None
    average_period_value: float | None
