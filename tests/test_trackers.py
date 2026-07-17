"""Integration tests for the custom tracker engine.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


async def _register_and_login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"bob_{suffix}@example.com",
        "username": f"bob_{suffix}",
        "password": "correct-horse-battery-staple",
    }
    await client.post("/api/v1/auth/register", json=creds)
    r = await client.post(
        "/api/v1/auth/login",
        json={"identifier": creds["email"], "password": creds["password"]},
    )
    return r.json()["access_token"]


@pytest.fixture
async def auth_headers(client: AsyncClient) -> dict[str, str]:
    token = await _register_and_login(client)
    return {"Authorization": f"Bearer {token}"}


async def test_full_tracker_lifecycle(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    # Create with mixed field types
    payload = {
        "name": "Workout Log",
        "icon": "dumbbell",
        "color": "#ff8800",
        "fields": [
            {"field_name": "Weight", "field_type": "number", "unit": "kg", "required": True},
            {"field_name": "Did cardio", "field_type": "boolean"},
            {
                "field_name": "Intensity",
                "field_type": "select",
                "options_json": {"options": ["low", "medium", "high"]},
            },
        ],
    }
    r = await client.post("/api/v1/trackers", json=payload, headers=auth_headers)
    assert r.status_code == 201, r.text
    tracker = r.json()
    tracker_id = tracker["id"]
    assert len(tracker["fields"]) == 3
    # select is stored as single_choice
    intensity = next(f for f in tracker["fields"] if f["field_name"] == "Intensity")
    assert intensity["field_type"] == "single_choice"

    # List shows it
    r = await client.get("/api/v1/trackers", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["total"] >= 1

    # Archive → restore
    r = await client.post(f"/api/v1/trackers/{tracker_id}/archive", headers=auth_headers)
    assert r.json()["is_archived"] is True
    r = await client.post(f"/api/v1/trackers/{tracker_id}/restore", headers=auth_headers)
    assert r.json()["is_archived"] is False

    # Update replaces fields
    r = await client.patch(
        f"/api/v1/trackers/{tracker_id}",
        json={"name": "Gym Log", "fields": [{"field_name": "Notes", "field_type": "text"}]},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Gym Log"
    assert len(r.json()["fields"]) == 1

    # Delete
    r = await client.delete(f"/api/v1/trackers/{tracker_id}", headers=auth_headers)
    assert r.status_code == 200
    r = await client.get(f"/api/v1/trackers/{tracker_id}", headers=auth_headers)
    assert r.status_code == 404


async def test_select_field_requires_options(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    r = await client.post(
        "/api/v1/trackers",
        json={
            "name": "Bad",
            "fields": [{"field_name": "Mood", "field_type": "select"}],
        },
        headers=auth_headers,
    )
    assert r.status_code == 422


async def test_duplicate_field_names_rejected(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    r = await client.post(
        "/api/v1/trackers",
        json={
            "name": "Dup",
            "fields": [
                {"field_name": "X", "field_type": "text"},
                {"field_name": "x", "field_type": "number"},
            ],
        },
        headers=auth_headers,
    )
    assert r.status_code == 422


async def test_cannot_access_other_users_tracker(client: AsyncClient) -> None:
    headers_a = {"Authorization": f"Bearer {await _register_and_login(client)}"}
    headers_b = {"Authorization": f"Bearer {await _register_and_login(client)}"}

    r = await client.post(
        "/api/v1/trackers", json={"name": "Private"}, headers=headers_a
    )
    tracker_id = r.json()["id"]

    # User B cannot see User A's tracker
    r = await client.get(f"/api/v1/trackers/{tracker_id}", headers=headers_b)
    assert r.status_code == 404
