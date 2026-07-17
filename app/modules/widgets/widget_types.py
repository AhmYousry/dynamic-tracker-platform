"""Widget-type registry — the extensibility core of the dashboard.

To add a new widget type:
  1. Define a `*Config` model (subclass `WidgetConfig`), overriding
     `tracker_refs()` / `goal_refs()` if it references those resources.
  2. Register it in `WIDGET_REGISTRY` with a stable string key + human label.

Nothing else changes: CRUD, routes and the service are all registry-driven, so
they pick up the new type automatically. The DB column is a plain VARCHAR, so
no migration is needed either.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError as PydanticValidationError

from app.shared.exceptions import ValidationError


class WidgetConfig(BaseModel):
    """Base for every widget configuration payload."""

    model_config = ConfigDict(extra="forbid")

    def tracker_refs(self) -> list[uuid.UUID]:
        """Tracker ids this config points at (for ownership validation)."""
        return []

    def goal_refs(self) -> list[uuid.UUID]:
        """Goal ids this config points at (for ownership validation)."""
        return []


# ── Built-in widget configs ──────────────────────────────────────────────────


class TrackerSummaryConfig(WidgetConfig):
    tracker_id: uuid.UUID

    def tracker_refs(self) -> list[uuid.UUID]:
        return [self.tracker_id]


class GoalProgressConfig(WidgetConfig):
    goal_id: uuid.UUID

    def goal_refs(self) -> list[uuid.UUID]:
        return [self.goal_id]


class RecentEntriesConfig(WidgetConfig):
    tracker_id: uuid.UUID
    limit: int = Field(5, ge=1, le=50)

    def tracker_refs(self) -> list[uuid.UUID]:
        return [self.tracker_id]


class AnalyticsChartConfig(WidgetConfig):
    tracker_id: uuid.UUID
    field_id: uuid.UUID | None = None
    chart_type: Literal["line", "bar", "pie", "heatmap"] = "line"

    def tracker_refs(self) -> list[uuid.UUID]:
        return [self.tracker_id]


class StreakWidgetConfig(WidgetConfig):
    tracker_id: uuid.UUID

    def tracker_refs(self) -> list[uuid.UUID]:
        return [self.tracker_id]


# ── Registry ─────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class WidgetSpec:
    type: str
    label: str
    config_model: type[WidgetConfig]


WIDGET_REGISTRY: dict[str, WidgetSpec] = {
    spec.type: spec
    for spec in (
        WidgetSpec("tracker_summary", "Tracker Summary", TrackerSummaryConfig),
        WidgetSpec("goal_progress", "Goal Progress", GoalProgressConfig),
        WidgetSpec("recent_entries", "Recent Entries", RecentEntriesConfig),
        WidgetSpec("analytics_chart", "Analytics Chart", AnalyticsChartConfig),
        WidgetSpec("streak_widget", "Streak Widget", StreakWidgetConfig),
    )
}


def known_types() -> list[str]:
    return list(WIDGET_REGISTRY.keys())


def validate_config(widget_type: str, raw: dict) -> WidgetConfig:
    """Validate raw config against the registered model for `widget_type`.

    Raises a domain `ValidationError` (→ HTTP 422) on unknown type or bad shape.
    """
    spec = WIDGET_REGISTRY.get(widget_type)
    if spec is None:
        raise ValidationError(
            f"Unknown widget_type '{widget_type}'.",
            details={"allowed": known_types()},
        )
    try:
        return spec.config_model.model_validate(raw)
    except PydanticValidationError as exc:
        raise ValidationError(
            "Invalid widget configuration.",
            details={"errors": exc.errors(include_url=False)},
        ) from exc
