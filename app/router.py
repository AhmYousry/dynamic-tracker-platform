"""Top-level v1 API router.

Each feature module exposes a `router` attribute; this file is the single
place where they get mounted under `/api/v1`. Health endpoints are mounted at
the root (outside the v1 prefix) because orchestrator probes hit a fixed path.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.modules.analytics.routes import router as analytics_router
from app.modules.auth.routes import router as auth_router
from app.modules.entries.routes import router as entries_router
from app.modules.favorites.routes import router as favorites_router
from app.modules.goals.routes import router as goals_router
from app.modules.reminders.routes import router as reminders_router
from app.modules.streaks.routes import router as streaks_router
from app.modules.templates.routes import router as templates_router
from app.modules.tracker_categories.routes import router as categories_router
from app.modules.trackers.routes import router as trackers_router
from app.modules.users.routes import router as settings_router
from app.modules.widgets.routes import router as widgets_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(
    categories_router, prefix="/template-categories", tags=["template-categories"]
)
api_router.include_router(templates_router, prefix="/templates", tags=["templates"])
api_router.include_router(trackers_router, prefix="/trackers", tags=["trackers"])
# Entries declare full paths (/trackers/{id}/entries and /entries/{id}).
api_router.include_router(entries_router, tags=["entries"])
# Goals declare full paths (/trackers/{id}/goals and /goals/{id}).
api_router.include_router(goals_router, tags=["goals"])
api_router.include_router(reminders_router, prefix="/reminders", tags=["reminders"])
# Favorites declare full paths (/trackers/{id}/favorite and /favorites).
api_router.include_router(favorites_router, tags=["favorites"])
api_router.include_router(widgets_router, prefix="/dashboard", tags=["dashboard"])
# Streaks declare full paths (/trackers/{id}/streak...).
api_router.include_router(streaks_router, tags=["streaks"])
# Analytics declare full paths (/trackers/{id}/analytics/...).
api_router.include_router(analytics_router, tags=["analytics"])
api_router.include_router(settings_router, prefix="/settings", tags=["settings"])
