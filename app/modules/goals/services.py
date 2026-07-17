"""Goal service — CRUD, progress, and statistics.

Goals are validated against the parent tracker's field definitions and are
owner-scoped (a user can only touch goals on their own trackers).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.enums import FieldType
from app.modules.goals.models import Goal, GoalAggregation, GoalPeriod
from app.modules.goals.periods import (
    Window,
    clamp,
    date_trunc_unit,
    enumerate_windows,
    period_window,
)
from app.modules.goals.repositories import GoalRepository
from app.modules.goals.schemas import (
    GoalCreate,
    GoalProgressOut,
    GoalStatisticsOut,
    GoalUpdate,
)
from app.modules.trackers.models import Tracker, TrackerField
from app.modules.trackers.repositories import TrackerRepository
from app.shared.exceptions import NotFoundError, ValidationError

_NUMERIC_FIELD_TYPES = {FieldType.NUMBER, FieldType.SCALE, FieldType.DURATION}


class GoalService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = GoalRepository(session)
        self.trackers = TrackerRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────

    async def get(self, goal_id: uuid.UUID, *, user_id: uuid.UUID) -> Goal:
        goal = await self.repo.get_owned(goal_id, user_id=user_id)
        if goal is None:
            raise NotFoundError("Goal not found.")
        return goal

    async def list_for_tracker(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> list[Goal]:
        await self._get_owned_tracker(tracker_id, user_id=user_id)
        return await self.repo.list_for_tracker(tracker_id=tracker_id)

    # ── Create / update / delete ──────────────────────────────────────────

    async def create(
        self, tracker_id: uuid.UUID, payload: GoalCreate, *, user_id: uuid.UUID
    ) -> Goal:
        tracker = await self._get_owned_tracker(tracker_id, user_id=user_id)
        self._validate_field(tracker, payload.field_id, payload.aggregation)

        goal = Goal(
            tracker_id=tracker_id,
            field_id=payload.field_id,
            aggregation=payload.aggregation,
            target_value=Decimal(str(payload.target_value)),
            target_type=payload.target_type,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_active=payload.is_active,
        )
        await self.repo.add(goal)
        await self.session.commit()
        await self.session.refresh(goal)
        return goal

    async def update(
        self, goal_id: uuid.UUID, payload: GoalUpdate, *, user_id: uuid.UUID
    ) -> Goal:
        goal = await self.get(goal_id, user_id=user_id)
        data = payload.model_dump(exclude_unset=True)

        # Resolve the post-update field/aggregation pairing for validation.
        new_field_id = data.get("field_id", goal.field_id)
        new_aggregation = data.get("aggregation", goal.aggregation)
        tracker = await self._get_owned_tracker(goal.tracker_id, user_id=user_id)
        self._validate_field(tracker, new_field_id, new_aggregation)

        # Date coherence after applying the patch.
        new_type = data.get("target_type", goal.target_type)
        new_start = data.get("start_date", goal.start_date)
        new_end = data.get("end_date", goal.end_date)
        if new_type is GoalPeriod.CUSTOM and new_end is None:
            raise ValidationError("A custom goal requires an end_date.")
        if new_end is not None and new_end < new_start:
            raise ValidationError("end_date must not be before start_date.")

        if "target_value" in data:
            data["target_value"] = Decimal(str(data["target_value"]))

        for key, value in data.items():
            setattr(goal, key, value)

        await self.session.commit()
        await self.session.refresh(goal)
        return goal

    async def delete(self, goal_id: uuid.UUID, *, user_id: uuid.UUID) -> None:
        goal = await self.get(goal_id, user_id=user_id)
        await self.repo.delete(goal)
        await self.session.commit()

    # ── Progress (current period) ─────────────────────────────────────────

    async def progress(
        self, goal_id: uuid.UUID, *, user_id: uuid.UUID, today: date | None = None
    ) -> GoalProgressOut:
        goal = await self.get(goal_id, user_id=user_id)
        ref = clamp(today or _utc_today(), goal.start_date, goal.end_date)
        window = period_window(
            goal.target_type,
            ref,
            goal_start=goal.start_date,
            goal_end=goal.end_date,
        )
        raw = await self._aggregate(goal, window)
        current = _to_float(raw)
        target = float(goal.target_value)

        achieved = current is not None and current >= target
        percentage = (current / target * 100.0) if (current is not None and target) else 0.0
        remaining = max(target - (current or 0.0), 0.0)

        return GoalProgressOut(
            goal_id=goal.id,
            target_type=goal.target_type,
            aggregation=goal.aggregation,
            period_start=window.start,
            period_end=window.end,
            target_value=target,
            current_value=current,
            percentage=round(percentage, 2),
            is_achieved=achieved,
            remaining=round(remaining, 4),
        )

    # ── Statistics (all periods) ──────────────────────────────────────────

    async def statistics(
        self, goal_id: uuid.UUID, *, user_id: uuid.UUID, today: date | None = None
    ) -> GoalStatisticsOut:
        goal = await self.get(goal_id, user_id=user_id)
        now = today or _utc_today()
        effective_end = min(goal.end_date, now) if goal.end_date else now

        windows = enumerate_windows(
            goal.target_type,
            goal_start=goal.start_date,
            effective_end=effective_end,
        )
        target = float(goal.target_value)

        # Pull all bucket values in one query (recurring) or aggregate the
        # single custom window directly.
        bucket_values = await self._bucket_values(goal, windows, effective_end)

        achieved_flags: list[bool] = []
        present_values: list[float] = []
        for win in windows:
            value = bucket_values.get(win.start)
            if value is not None:
                present_values.append(value)
            achieved_flags.append(value is not None and value >= target)

        total = len(windows)
        achieved = sum(achieved_flags)
        success_rate = (achieved / total * 100.0) if total else 0.0

        return GoalStatisticsOut(
            goal_id=goal.id,
            target_type=goal.target_type,
            aggregation=goal.aggregation,
            range_start=goal.start_date,
            range_end=effective_end,
            total_periods=total,
            periods_achieved=achieved,
            success_rate=round(success_rate, 2),
            current_streak=_current_streak(achieved_flags),
            longest_streak=_longest_streak(achieved_flags),
            best_value=round(max(present_values), 4) if present_values else None,
            average_period_value=(
                round(sum(present_values) / len(present_values), 4)
                if present_values
                else None
            ),
        )

    # ── Aggregation helpers ───────────────────────────────────────────────

    async def _aggregate(self, goal: Goal, window: Window) -> Decimal | int | None:
        lo, hi = window.to_utc_datetime_range()
        return await self.repo.aggregate_window(
            tracker_id=goal.tracker_id,
            field_id=goal.field_id,
            aggregation=goal.aggregation,
            start_dt=lo,
            end_dt=hi,
        )

    async def _bucket_values(
        self, goal: Goal, windows: list[Window], effective_end: date
    ) -> dict[date, float | None]:
        if not windows:
            return {}

        if goal.target_type is GoalPeriod.CUSTOM:
            raw = await self._aggregate(goal, windows[0])
            return {windows[0].start: _to_float(raw)}

        lo, _ = windows[0].to_utc_datetime_range()
        _, hi = windows[-1].to_utc_datetime_range()
        raw_buckets = await self.repo.aggregate_buckets(
            tracker_id=goal.tracker_id,
            field_id=goal.field_id,
            aggregation=goal.aggregation,
            trunc_unit=date_trunc_unit(goal.target_type),
            start_dt=lo,
            end_dt=hi,
        )
        return {bucket: _to_float(value) for bucket, value in raw_buckets.items()}

    # ── Validation ────────────────────────────────────────────────────────

    async def _get_owned_tracker(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> Tracker:
        tracker = await self.trackers.get_owned(tracker_id, user_id=user_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        return tracker

    def _validate_field(
        self,
        tracker: Tracker,
        field_id: uuid.UUID | None,
        aggregation: GoalAggregation,
    ) -> None:
        if field_id is None:
            if aggregation is not GoalAggregation.COUNT:
                raise ValidationError(
                    f"aggregation='{aggregation.value}' requires a field_id."
                )
            return

        field: TrackerField | None = next(
            (f for f in tracker.fields if f.id == field_id), None
        )
        if field is None:
            raise ValidationError(
                "field_id does not belong to this tracker.",
                details={"field_id": str(field_id)},
            )
        if (
            aggregation is not GoalAggregation.COUNT
            and field.field_type not in _NUMERIC_FIELD_TYPES
        ):
            raise ValidationError(
                f"aggregation='{aggregation.value}' requires a numeric field "
                f"(number/scale/duration), but '{field.field_name}' is "
                f"'{field.field_type.value}'.",
                details={"field_id": str(field_id)},
            )


# ── Module-level pure helpers ────────────────────────────────────────────────


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


def _to_float(value: Decimal | int | float | None) -> float | None:
    if value is None:
        return None
    return float(value)


def _current_streak(flags: list[bool]) -> int:
    """Consecutive achieved periods counting back from the most recent."""
    streak = 0
    for flag in reversed(flags):
        if flag:
            streak += 1
        else:
            break
    return streak


def _longest_streak(flags: list[bool]) -> int:
    longest = current = 0
    for flag in flags:
        current = current + 1 if flag else 0
        longest = max(longest, current)
    return longest
