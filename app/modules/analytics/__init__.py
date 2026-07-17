"""Analytics module — generic, field-type-aware analytics engine."""

from app.modules.analytics.range import AnalyticsView
from app.modules.analytics.routes import router
from app.modules.analytics.services import AnalyticsService

__all__ = ["router", "AnalyticsService", "AnalyticsView"]
