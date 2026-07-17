"""Integration tests for favorites + archive interaction.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


async def _login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"finn_{suffix}@example.com",
        "username": f"finn_{suffix}",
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


async def _make_tracker(client: AsyncClient, headers: dict[str, str], name: str) -> str:
    r = await client.post("/api/v1/trackers", json={"name": name}, headers=headers)
    return r.json()["id"]


async def test_add_remove_list_favorites(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    tid = await _make_tracker(client, headers, "Mood")

    # Add favorite → tracker reports is_favorite
    r = await client.put(f"/api/v1/trackers/{tid}/favorite", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["is_favorite"] is True

    # Idempotent add
    r = await client.put(f"/api/v1/trackers/{tid}/favorite", headers=headers)
    assert r.status_code == 200

    # List favorites
    r = await client.get("/api/v1/favorites", headers=headers)
    assert any(t["id"] == tid for t in r.json())

    # Remove favorite
    r = await client.delete(f"/api/v1/trackers/{tid}/favorite", headers=headers)
    assert r.json()["is_favorite"] is False

    r = await client.get("/api/v1/favorites", headers=headers)
    assert all(t["id"] != tid for t in r.json())


async def test_active_and_archived_filters(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    active = await _make_tracker(client, headers, "Active one")
    archived = await _make_tracker(client, headers, "Archived one")
    await client.post(f"/api/v1/trackers/{archived}/archive", headers=headers)

    # Active filter
    r = await client.get("/api/v1/trackers?archived=false", headers=headers)
    ids = {t["id"] for t in r.json()["items"]}
    assert active in ids and archived not in ids

    # Archived filter
    r = await client.get("/api/v1/trackers?archived=true", headers=headers)
    ids = {t["id"] for t in r.json()["items"]}
    assert archived in ids and active not in ids


async def test_favorites_can_filter_archived(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    tid = await _make_tracker(client, headers, "Fav then archive")
    await client.put(f"/api/v1/trackers/{tid}/favorite", headers=headers)
    await client.post(f"/api/v1/trackers/{tid}/archive", headers=headers)

    # Favorited but archived → excluded from active-only favorites
    r = await client.get("/api/v1/favorites?archived=false", headers=headers)
    assert all(t["id"] != tid for t in r.json())

    # Present in archived-only favorites
    r = await client.get("/api/v1/favorites?archived=true", headers=headers)
    assert any(t["id"] == tid for t in r.json())


async def test_cannot_favorite_other_users_tracker(client: AsyncClient) -> None:
    headers_a = {"Authorization": f"Bearer {await _login(client)}"}
    headers_b = {"Authorization": f"Bearer {await _login(client)}"}
    tid = await _make_tracker(client, headers_a, "A's tracker")

    r = await client.put(f"/api/v1/trackers/{tid}/favorite", headers=headers_b)
    assert r.status_code == 404
