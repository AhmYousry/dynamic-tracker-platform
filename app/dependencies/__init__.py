"""FastAPI dependency providers.

Re-exported from this package so route handlers can import from a single,
predictable location (`from app.dependencies import get_db, get_redis`).
"""

from app.dependencies.database import get_db
from app.dependencies.pagination import PaginationParams, pagination_params
from app.dependencies.redis import get_redis

__all__ = ["get_db", "get_redis", "PaginationParams", "pagination_params"]
