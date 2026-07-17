"""Integration tests for the goals module.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest
from httpx import AsyncClient


async def _login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"dan_{suffix}@example.com",
        "username": f"dan_{suffix}",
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


@pytest.fixture
async def tracker(client: AsyncClient, headers: dict[str, str]) -> dict:
    payload = {
        "name": "Running",
        "fields": [
            {"field_name": "Distance", "field_type": "number", "unit": "km"},
        ],
    }
    r = await client.post("/api/v1/trackers", json=payload, headers=headers)
    return r.json()


async def test_create_count_goal_and_progress(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    today = date.today()
    goal = {
        "aggregation": "count",
        "target_value": 3,
        "target_type": "daily",
        "start_date": (today - timedelta(days=1)).isoformat(),
        "end_date": (today + timedelta(days=7)).isoformat(),
    }
    r = await client.post(f"/api/v1/trackers/{tid}/goals", json=goal, headers=headers)
    assert r.status_code == 201, r.text
    goal_id = r.json()["id"]

    # No entries yet → 0 progress
    r = await client.get(f"/api/v1/goals/{goal_id}/progress", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["current_value"] == 0
    assert body["is_achieved"] is False
    assert body["remaining"] == 3

    # Log 3 entries today
    for _ in range(3):
        await client.post(
            f"/api/v1/trackers/{tid}/entries",
            json={"values": []},
            headers=headers,
        )

    r = await client.get(f"/api/v1/goals/{goal_id}/progress", headers=headers)
    body = r.json()
    assert body["current_value"] == 3
    assert body["is_achieved"] is True
    assert body["percentage"] == 100.0


async def test_sum_goal_requires_numeric_field(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    field_id = tracker["fields"][0]["id"]
    today = date.today()

    goal = {
        "field_id": field_id,
        "aggregation": "sum",
        "target_value": 10,
        "target_type": "weekly",
        "start_date": today.isoformat(),
    }
    r = await client.post(f"/api/v1/trackers/{tid}/goals", json=goal, headers=headers)
    assert r.status_code == 201, r.text
    goal_id = r.json()["id"]

    # Log distances summing to 12
    for dist in (5, 7):
        await client.post(
            f"/api/v1/trackers/{tid}/entries",
            json={"values": [{"field_id": field_id, "value": dist}]},
            headers=headers,
        )

    r = await client.get(f"/api/v1/goals/{goal_id}/progress", headers=headers)
    body = r.json()
    assert body["current_value"] == 12
    assert body["is_achieved"] is True

    # Statistics returns a coherent shape
    r = await client.get(f"/api/v1/goals/{goal_id}/statistics", headers=headers)
    assert r.status_code == 200
    stats = r.json()
    assert stats["total_periods"] >= 1
    assert stats["periods_achieved"] >= 1
    assert stats["current_streak"] >= 1


async def test_sum_aggregation_without_field_rejected(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    goal = {
        "aggregation": "sum",
        "target_value": 10,
        "target_type": "daily",
        "start_date": date.today().isoformat(),
    }
    r = await client.post(f"/api/v1/trackers/{tid}/goals", json=goal, headers=headers)
    assert r.status_code == 422


async def test_custom_goal_requires_end_date(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    goal = {
        "aggregation": "count",
        "target_value": 5,
        "target_type": "custom",
        "start_date": date.today().isoformat(),
    }
    r = await client.post(f"/api/v1/trackers/{tid}/goals", json=goal, headers=headers)
    assert r.status_code == 422
