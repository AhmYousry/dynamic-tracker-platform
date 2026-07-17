"""Central registry of every ORM model.

Alembic's autogenerate inspects `Base.metadata` to detect schema drift. Models
are only registered there when the class is imported, so this module is the
single place where every module's ORM models get pulled in. Add new modules
here as their `models.py` is created.
"""

from __future__ import annotations

from app.modules.auth.models import RefreshToken
from app.modules.entries.models import TrackerEntry, TrackerEntryValue
from app.modules.favorites.models import FavoriteTracker
from app.modules.goals.models import Goal
from app.modules.reminders.models import Reminder
from app.modules.templates.models import TrackerTemplate, TrackerTemplateField
from app.modules.tracker_categories.models import TemplateCategory
from app.modules.trackers.models import Tracker, TrackerField
from app.modules.streaks.models import TrackerStreak
from app.modules.users.models import User, UserPreferences
from app.modules.widgets.models import DashboardWidget

__all__ = [
    "User",
    "RefreshToken",
    "TemplateCategory",
    "TrackerTemplate",
    "TrackerTemplateField",
    "Tracker",
    "TrackerField",
    "TrackerEntry",
    "TrackerEntryValue",
    "Goal",
    "Reminder",
    "FavoriteTracker",
    "DashboardWidget",
    "TrackerStreak",
    "UserPreferences",
]
