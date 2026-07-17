"""Integration tests for the streak endpoints + entry hooks.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


async def _login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"hank_{suffix}@example.com",
        "username": f"hank_{suffix}",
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
async def tracker_id(client: AsyncClient, headers: dict[str, str]) -> str:
    r = await client.post(
        "/api/v1/trackers",
        json={"name": "Meditation", "fields": [{"field_name": "Mins", "field_type": "number"}]},
        headers=headers,
    )
    return r.json()["id"]


async def test_streak_initializes_and_updates_on_entry(
    client: AsyncClient, headers: dict[str, str], tracker_id: str
) -> None:
    # No entries yet → zeros
    r = await client.get(f"/api/v1/trackers/{tracker_id}/streak", headers=headers)
    assert r.status_code == 200
    assert r.json()["current_streak"] == 0
    assert r.json()["longest_streak"] == 0
    assert r.json()["last_entry_date"] is None

    # Add an entry today → streak becomes 1 and is active
    await client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"values": []},
        headers=headers,
    )
    r = await client.get(
        f"/api/v1/trackers/{tracker_id}/streak/current", headers=headers
    )
    assert r.json()["current_streak"] == 1
    assert r.json()["active_streak"] == 1
    assert r.json()["is_active"] is True


async def test_longest_endpoint(
    client: AsyncClient, headers: dict[str, str], tracker_id: str
) -> None:
    await client.post(
        f"/api/v1/trackers/{tracker_id}/entries", json={"values": []}, headers=headers
    )
    r = await client.get(
        f"/api/v1/trackers/{tracker_id}/streak/longest", headers=headers
    )
    assert r.status_code == 200
    assert r.json()["longest_streak"] >= 1


async def test_badges(
    client: AsyncClient, headers: dict[str, str], tracker_id: str
) -> None:
    await client.post(
        f"/api/v1/trackers/{tracker_id}/entries", json={"values": []}, headers=headers
    )
    r = await client.get(
        f"/api/v1/trackers/{tracker_id}/streak/badges", headers=headers
    )
    assert r.status_code == 200
    badges = {b["code"]: b["earned"] for b in r.json()}
    assert badges["first_entry"] is True
    assert badges["streak_30"] is False


async def test_streak_owner_scoped(client: AsyncClient, tracker_id: str) -> None:
    other = {"Authorization": f"Bearer {await _login(client)}"}
    r = await client.get(f"/api/v1/trackers/{tracker_id}/streak", headers=other)
    assert r.status_code == 404
