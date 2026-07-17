"""OpenAPI metadata — description and tag groups for the docs UI.

Kept out of `main.py` so the app factory stays focused on wiring.
"""

from __future__ import annotations

API_DESCRIPTION = """
Backend API for the **Dynamic Tracker Platform** — create trackers (from
templates or custom), define typed dynamic fields, log entries, set goals and
reminders, view analytics, build dashboards from widgets, and track streaks.

### Conventions
- **Auth:** Bearer JWT. Obtain a token via `POST /api/v1/auth/login`, then use
  the **Authorize** button. Access tokens are short-lived; rotate with
  `POST /api/v1/auth/refresh`.
- **Errors:** consistent shape — `{"error": {"code", "message", "details?}}`.
- **Lists:** paginated responses use a `Page` envelope
  (`items`, `total`, `page`, `size`, `pages`, `has_next`, `has_prev`).
- **Sorting:** list endpoints accept `?sort=field` or `?sort=-field` (descending),
  comma-separated for multiple keys, restricted to an allow-list per resource.
- **Request tracing:** every response carries an `X-Request-ID` header.
""".strip()

# Order here controls the order of sections in the docs UI.
TAGS_METADATA: list[dict[str, str]] = [
    {"name": "health", "description": "Liveness and readiness probes."},
    {"name": "auth", "description": "Registration, login, token refresh, logout."},
    {"name": "settings", "description": "Profile, credentials, theme, notifications, preferences."},
    {"name": "template-categories", "description": "Template taxonomy (admin-managed)."},
    {"name": "templates", "description": "Browse and clone tracker templates."},
    {"name": "trackers", "description": "Custom trackers: CRUD, archive, search, sort."},
    {"name": "entries", "description": "Typed, validated entry values per tracker."},
    {"name": "goals", "description": "Targets with progress and statistics."},
    {"name": "reminders", "description": "Scheduled reminders (daily/weekly/monthly)."},
    {"name": "favorites", "description": "Favorite trackers."},
    {"name": "dashboard", "description": "Composable dashboard widgets."},
    {"name": "streaks", "description": "Consecutive-day streaks and achievement badges."},
    {"name": "analytics", "description": "Field-type-aware analytics and trends."},
]

CONTACT = {"name": "Dynamic Tracker Platform"}
LICENSE_INFO = {"name": "Proprietary"}
