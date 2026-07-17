"""Health endpoints.

Three routes by intent:
- `/health` and `/health/live` are liveness probes — return 200 if the process
  is responsive. Cheap, used by orchestrators to decide if a pod is alive.
- `/health/ready` is a readiness probe — actually checks dependencies (DB,
  Redis). Used to decide whether to route traffic to this instance.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.dependencies import get_db, get_redis

router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str


class ReadinessCheck(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float | None = None
    error: str | None = None


class ReadinessStatus(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, ReadinessCheck]


@router.get("/health", response_model=HealthStatus)
async def health() -> HealthStatus:
    return HealthStatus(
        status="ok",
        service=settings.project_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get("/health/live", response_model=HealthStatus)
async def live() -> HealthStatus:
    return await health()


@router.get("/health/ready", response_model=ReadinessStatus)
async def ready(
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> ReadinessStatus:
    import time

    checks: dict[str, ReadinessCheck] = {}

    # PostgreSQL
    t0 = time.perf_counter()
    try:
        await db.execute(text("SELECT 1"))
        checks["postgres"] = ReadinessCheck(
            status="ok",
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    except Exception as exc:
        checks["postgres"] = ReadinessCheck(status="error", error=str(exc))

    # Redis
    t0 = time.perf_counter()
    try:
        await redis.ping()
        checks["redis"] = ReadinessCheck(
            status="ok",
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    except Exception as exc:
        checks["redis"] = ReadinessCheck(status="error", error=str(exc))

    overall: Literal["ok", "degraded"] = (
        "ok" if all(c.status == "ok" for c in checks.values()) else "degraded"
    )
    if overall != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessStatus(status=overall, checks=checks)
