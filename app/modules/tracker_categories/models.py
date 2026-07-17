"""Template-category ORM model.

The `template_categories` table is intentionally minimal — id, name, icon —
and is referenced by `tracker_templates.category_id` (and later by
`trackers.category_id`).
"""

from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, UUIDPrimaryKeyMixin


class TemplateCategory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "template_categories"

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
    )
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)

    def __repr__(self) -> str:
        return f"<TemplateCategory id={self.id} name={self.name!r}>"
