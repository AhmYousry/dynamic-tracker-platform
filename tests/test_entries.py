"""Integration tests for the dynamic entry system.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


async def _register_and_login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"carol_{suffix}@example.com",
        "username": f"carol_{suffix}",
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
    token = await _register_and_login(client)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def tracker(client: AsyncClient, headers: dict[str, str]) -> dict:
    payload = {
        "name": "Health",
        "fields": [
            {"field_name": "Weight", "field_type": "number", "unit": "kg", "required": True},
            {"field_name": "Slept well", "field_type": "boolean"},
            {"field_name": "Day", "field_type": "date"},
            {
                "field_name": "Mood",
                "field_type": "select",
                "options_json": {"options": ["good", "ok", "bad"]},
            },
        ],
    }
    r = await client.post("/api/v1/trackers", json=payload, headers=headers)
    return r.json()


def _field(tracker: dict, name: str) -> str:
    return next(f["id"] for f in tracker["fields"] if f["field_name"] == name)


async def test_create_get_update_delete_entry(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    body = {
        "values": [
            {"field_id": _field(tracker, "Weight"), "value": 72.5},
            {"field_id": _field(tracker, "Slept well"), "value": True},
            {"field_id": _field(tracker, "Day"), "value": "2026-06-01"},
            {"field_id": _field(tracker, "Mood"), "value": "good"},
        ]
    }
    r = await client.post(f"/api/v1/trackers/{tid}/entries", json=body, headers=headers)
    assert r.status_code == 201, r.text
    entry = r.json()
    entry_id = entry["id"]
    assert len(entry["values"]) == 4
    weight = next(v for v in entry["values"] if v["field_name"] == "Weight")
    assert weight["value"] == 72.5

    # List
    r = await client.get(f"/api/v1/trackers/{tid}/entries", headers=headers)
    assert r.status_code == 200
    assert r.json()["total"] == 1

    # Get
    r = await client.get(f"/api/v1/entries/{entry_id}", headers=headers)
    assert r.status_code == 200

    # Update (replace values)
    r = await client.put(
        f"/api/v1/entries/{entry_id}",
        json={"values": [{"field_id": _field(tracker, "Weight"), "value": 70}]},
        headers=headers,
    )
    assert r.status_code == 200
    assert len(r.json()["values"]) == 1

    # Delete
    r = await client.delete(f"/api/v1/entries/{entry_id}", headers=headers)
    assert r.status_code == 200
    r = await client.get(f"/api/v1/entries/{entry_id}", headers=headers)
    assert r.status_code == 404


async def test_required_field_missing_returns_422(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    # Weight is required but omitted
    r = await client.post(
        f"/api/v1/trackers/{tid}/entries",
        json={"values": [{"field_id": _field(tracker, "Mood"), "value": "ok"}]},
        headers=headers,
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


async def test_bad_types_and_select_options(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    body = {
        "values": [
            {"field_id": _field(tracker, "Weight"), "value": "not-a-number"},
            {"field_id": _field(tracker, "Mood"), "value": "ecstatic"},
        ]
    }
    r = await client.post(f"/api/v1/trackers/{tid}/entries", json=body, headers=headers)
    assert r.status_code == 422
    errors = r.json()["error"]["details"]["errors"]
    # Both the bad number and the invalid select option should be reported.
    messages = {e["field_name"]: e["message"] for e in errors}
    assert "Weight" in messages
    assert "Mood" in messages


async def test_unknown_field_rejected(
    client: AsyncClient, headers: dict[str, str], tracker: dict
) -> None:
    tid = tracker["id"]
    r = await client.post(
        f"/api/v1/trackers/{tid}/entries",
        json={"values": [{"field_id": str(uuid.uuid4()), "value": 1}]},
        headers=headers,
    )
    assert r.status_code == 422
