"""Dashboard widgets module — registry-driven, extensible widget system."""

from app.modules.widgets.models import DashboardWidget
from app.modules.widgets.routes import router
from app.modules.widgets.widget_types import WIDGET_REGISTRY, WidgetSpec

__all__ = ["router", "DashboardWidget", "WIDGET_REGISTRY", "WidgetSpec"]
