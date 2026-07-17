"""Goals module — targets with progress + statistics across periods."""

from app.modules.goals.models import Goal, GoalAggregation, GoalPeriod
from app.modules.goals.routes import router

__all__ = ["router", "Goal", "GoalAggregation", "GoalPeriod"]
