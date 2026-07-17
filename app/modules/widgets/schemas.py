"""Pydantic schemas for dashboard widgets."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.shared.schemas import APIModel


class WidgetCreate(APIModel):
    # `widget_type` is validated against the registry in the service, so it is a
    # plain string here (keeps the module open to new types without edits).
    widget_type: str = Field(..., min_length=1, max_length=50)
    configuration_json: dict = Field(default_factory=dict)
    position: int | None = Field(
        None, ge=0, description="Defaults to the end of the dashboard if omitted"
    )


class WidgetConfigure(APIModel):
    # Reconfigure an existing widget. The widget_type is immutable.
    configuration_json: dict


class WidgetReorder(APIModel):
    ordered_ids: list[uuid.UUID] = Field(
        ..., min_length=1, description="All of the user's widget ids in desired order"
    )


class WidgetOut(APIModel):
    id: uuid.UUID
    user_id: uuid.UUID
    widget_type: str
    position: int
    configuration_json: dict
    created_at: datetime
    updated_at: datetime


class WidgetTypeOut(APIModel):
    """Catalog entry describing an available widget type."""

    type: str
    label: str
    config_schema: dict = Field(..., description="JSON Schema for the config payload")
