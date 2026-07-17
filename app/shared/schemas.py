"""Shared Pydantic v2 schemas used across modules."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class APIModel(BaseModel):
    """Base for every API schema in the codebase.

    - `from_attributes=True` lets us return ORM rows directly.
    - `populate_by_name=True` supports both alias and field-name input.
    - Extra fields are rejected by default to keep payload contracts tight.
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        extra="forbid",
        str_strip_whitespace=True,
    )


class Page(APIModel, Generic[T]):
    """Standard paginated response envelope.

    Construct with `Page[T].create(...)` so the derived fields (`pages`,
    `has_next`, `has_prev`) are computed consistently.
    """

    items: list[T]
    total: int = Field(..., ge=0, description="Total matching items across all pages")
    page: int = Field(..., ge=1, description="Current 1-indexed page")
    size: int = Field(..., ge=1, description="Page size")
    pages: int = Field(..., ge=0, description="Total number of pages")
    has_next: bool = Field(..., description="Whether a next page exists")
    has_prev: bool = Field(..., description="Whether a previous page exists")

    @classmethod
    def create(cls, *, items: list[T], total: int, page: int, size: int) -> "Page[T]":
        pages = (total + size - 1) // size if size else 0
        return cls(
            items=items,
            total=total,
            page=page,
            size=size,
            pages=pages,
            has_next=page < pages,
            has_prev=page > 1,
        )


class MessageResponse(APIModel):
    """Tiny payload for endpoints that have no resource to return."""

    message: str
