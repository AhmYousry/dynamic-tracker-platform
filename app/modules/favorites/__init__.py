"""Favorites module — user ↔ tracker favorites via favorite_trackers."""

from app.modules.favorites.models import FavoriteTracker
from app.modules.favorites.routes import router

__all__ = ["router", "FavoriteTracker"]
