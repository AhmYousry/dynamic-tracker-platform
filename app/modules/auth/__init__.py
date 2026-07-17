"""Auth module — JWT-based authentication and role-based authorization."""

from app.modules.auth.dependencies import get_current_user, require_admin, require_role
from app.modules.auth.routes import router

__all__ = ["router", "get_current_user", "require_admin", "require_role"]
