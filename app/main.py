"""FastAPI application factory.

The module exposes a module-level `app` for uvicorn / gunicorn, and a
`create_app()` factory for tests that need an isolated instance.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.core.openapi import (
    API_DESCRIPTION,
    CONTACT,
    LICENSE_INFO,
    TAGS_METADATA,
)
from app.core.redis import create_redis_client, create_redis_pool
from app.database.session import engine
from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.router import api_router
from app.shared.exceptions import register_exception_handlers
from app.shared.health import router as health_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Acquire/release process-wide resources (Redis pool, DB engine)."""
    logger.info(
        "startup",
        environment=settings.environment,
        debug=settings.debug,
    )
    pool = create_redis_pool()
    app.state.redis_pool = pool
    app.state.redis = create_redis_client(pool)

    try:
        yield
    finally:
        logger.info("shutdown")
        await app.state.redis.aclose()
        await pool.aclose()
        await engine.dispose()


def create_app() -> FastAPI:
    setup_logging()

    app = FastAPI(
        title=settings.project_name,
        version=settings.app_version,
        description=API_DESCRIPTION,
        summary="Flexible personal-tracking platform API.",
        contact=CONTACT,
        license_info=LICENSE_INFO,
        openapi_tags=TAGS_METADATA,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
    )

    # Order matters: outermost runs first on the way in, last on the way out.
    # CORS → request id → logging → rate limit → security headers → app.
    # NOTE: response compression (gzip/brotli) is intentionally done at the
    # edge (reverse proxy / ingress), not in-app — the ASGI GZipMiddleware
    # interacts poorly with the BaseHTTPMiddleware stack here.
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-API-Version"],
    )

    register_exception_handlers(app)

    # Health probes live at the root so orchestrators hit a stable path.
    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    logger.info("application_initialized", api_prefix=settings.api_v1_prefix)
    return app


app = create_app()
