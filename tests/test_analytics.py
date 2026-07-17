"""Integration tests for the analytics engine.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


async def _login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"ivy_{suffix}@example.com",
        "username": f"ivy_{suffix}",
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
        "name": "Health",
        "fields": [
            {"field_name": "Weight", "field_type": "number", "unit": "kg"},
            {"field_name": "Workout done", "field_type": "boolean"},
            {"field_name": "Wake time", "field_type": "time"},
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


async def _add_entry(client, headers, tid, values):
    return await client.post(
        f"/api/v1/trackers/{tid}/entries", json={"values": values}, headers=headers
    )


async def test_number_analytics(client: AsyncClient, headers: dict[str, str], tracker: dict) -> None:
    tid = tracker["id"]
    wid = _field(tracker, "Weight")
    for v in (70, 72, 74):
        await _add_entry(client, headers, tid, [{"field_id": wid, "value": v}])

    r = await client.get(
        f"/api/v1/trackers/{tid}/analytics/fields/{wid}?view=daily", headers=headers
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["result"]["kind"] == "number"
    assert body["result"]["count"] == 3
    assert body["result"]["minimum"] == 70.0
    assert body["result"]["maximum"] == 74.0
    assert body["result"]["average"] == 72.0


async def test_boolean_analytics(client: AsyncClient, headers: dict[str, str], tracker: dict) -> None:
    tid = tracker["id"]
    bid = _field(tracker, "Workout done")
    for v in (True, True, False):
        await _add_entry(client, headers, tid, [{"field_id": bid, "value": v}])

    r = await client.get(
        f"/api/v1/trackers/{tid}/analytics/fields/{bid}?view=weekly", headers=headers
    )
    body = r.json()
    assert body["result"]["kind"] == "boolean"
    assert body["result"]["true_count"] == 2
    assert body["result"]["false_count"] == 1
    assert body["result"]["true_percentage"] == pytest.approx(66.67, abs=0.1)


async def test_time_heatmap(client: AsyncClient, headers: dict[str, str], tracker: dict) -> None:
    tid = tracker["id"]
    fid = _field(tracker, "Wake time")
    await _add_entry(client, headers, tid, [{"field_id": fid, "value": "07:30:00"}])

    r = await client.get(
        f"/api/v1/trackers/{tid}/analytics/fields/{fid}?view=monthly", headers=headers
    )
    body = r.json()
    assert body["result"]["kind"] == "time"
    assert body["result"]["count"] == 1
    assert any(cell["hour"] == 7 for cell in body["result"]["heatmap"])


async def test_category_analytics(client: AsyncClient, headers: dict[str, str], tracker: dict) -> None:
    tid = tracker["id"]
    fid = _field(tracker, "Mood")
    for v in ("good", "good", "bad"):
        await _add_entry(client, headers, tid, [{"field_id": fid, "value": v}])

    r = await client.get(
        f"/api/v1/trackers/{tid}/analytics/fields/{fid}?view=daily", headers=headers
    )
    body = r.json()
    assert body["result"]["kind"] == "category"
    top = body["result"]["distribution"][0]
    assert top["value"] == "good" and top["count"] == 2


async def test_overview(client: AsyncClient, headers: dict[str, str], tracker: dict) -> None:
    tid = tracker["id"]
    wid = _field(tracker, "Weight")
    await _add_entry(client, headers, tid, [{"field_id": wid, "value": 80}])

    r = await client.get(
        f"/api/v1/trackers/{tid}/analytics/overview?view=daily", headers=headers
    )
    assert r.status_code == 200
    body = r.json()
    assert body["total_entries"] == 1
    assert len(body["fields"]) == 4


async def test_custom_requires_dates(client: AsyncClient, headers: dict[str, str], tracker: dict) -> None:
    tid = tracker["id"]
    wid = _field(tracker, "Weight")
    r = await client.get(
        f"/api/v1/trackers/{tid}/analytics/fields/{wid}?view=custom", headers=headers
    )
    assert r.status_code == 422
