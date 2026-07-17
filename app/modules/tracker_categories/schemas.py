"""Pydantic schemas for the template-category resource."""

from __future__ import annotations

import uuid

from pydantic import Field

from app.shared.schemas import APIModel


class CategoryCreate(APIModel):
    name: str = Field(..., min_length=1, max_length=100)
    icon: str | None = Field(None, max_length=50)


class CategoryUpdate(APIModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    icon: str | None = Field(None, max_length=50)


class CategoryOut(APIModel):
    id: uuid.UUID
    name: str
    icon: str | None
