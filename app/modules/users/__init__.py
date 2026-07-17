"""Users module — owns the `User` model, preferences, and settings APIs.

Note: the settings `router` is intentionally *not* re-exported here. `users` is
imported very early in the dependency graph (auth schemas reference
`users.models`), and `users.routes` imports `auth.dependencies` — eagerly
pulling routes into this package would create an import cycle. The router is
imported directly from `app.modules.users.routes` where it's mounted.
"""

from app.modules.users.models import Role, ThemeType, User, UserPreferences
from app.modules.users.repositories import (
    UserPreferencesRepository,
    UserRepository,
)

__all__ = [
    "Role",
    "ThemeType",
    "User",
    "UserPreferences",
    "UserRepository",
    "UserPreferencesRepository",
]
