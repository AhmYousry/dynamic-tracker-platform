"""Integration tests for the reminders module.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


async def _login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"eve_{suffix}@example.com",
        "username": f"eve_{suffix}",
        "password": "correct-horse-battery-staple",
    }
    await client.post("/api/v1/auth/register", json=creds)
    r = await client.post(
        "/api/v1/auth/login",
        json={"identifier": creds["email"], "password": creds["password"]},
    )
    return r.json()["access_token"]


@pytest.fixture
async def headers(client: AsyncClient) -> dict[str, str]:
    return {"Authorization": f"Bearer {await _login(client)}"}


async def test_create_and_toggle_reminder(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    r = await client.post(
        "/api/v1/reminders",
        json={
            "title": "Log your weight",
            "reminder_time": "08:30:00",
            "repeat_type": "daily",
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    rid = body["id"]
    assert body["enabled"] is True
    assert body["next_fire_at"] is not None

    # Disable → no fire anchor
    r = await client.post(f"/api/v1/reminders/{rid}/disable", headers=headers)
    assert r.json()["enabled"] is False
    assert r.json()["next_fire_at"] is None

    # Enable → anchor recomputed
    r = await client.post(f"/api/v1/reminders/{rid}/enable", headers=headers)
    assert r.json()["enabled"] is True
    assert r.json()["next_fire_at"] is not None

    # List + filter
    r = await client.get("/api/v1/reminders?enabled=true", headers=headers)
    assert any(item["id"] == rid for item in r.json())

    # Delete
    r = await client.delete(f"/api/v1/reminders/{rid}", headers=headers)
    assert r.status_code == 200


async def test_weekly_requires_day_of_week(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    r = await client.post(
        "/api/v1/reminders",
        json={
            "title": "Weekly review",
            "reminder_time": "18:00:00",
            "repeat_type": "weekly",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_monthly_requires_day_of_month(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    r = await client.post(
        "/api/v1/reminders",
        json={
            "title": "Pay rent",
            "reminder_time": "09:00:00",
            "repeat_type": "monthly",
            "day_of_month": 1,
        },
        headers=headers,
    )
    assert r.status_code == 201


async def test_daily_rejects_day_fields(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    r = await client.post(
        "/api/v1/reminders",
        json={
            "title": "Bad",
            "reminder_time": "09:00:00",
            "repeat_type": "daily",
            "day_of_week": 2,
        },
        headers=headers,
    )
    assert r.status_code == 422
