"""Template/tracker category taxonomy module."""

from app.modules.tracker_categories.models import TemplateCategory
from app.modules.tracker_categories.routes import router

__all__ = ["router", "TemplateCategory"]
