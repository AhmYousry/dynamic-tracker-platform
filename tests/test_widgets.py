"""Integration tests for the dashboard widget system.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


async def _login(client: AsyncClient) -> str:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"gwen_{suffix}@example.com",
        "username": f"gwen_{suffix}",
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


async def _tracker(client: AsyncClient, headers: dict[str, str]) -> str:
    r = await client.post("/api/v1/trackers", json={"name": "T"}, headers=headers)
    return r.json()["id"]


async def test_widget_types_catalog(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    r = await client.get("/api/v1/dashboard/widget-types", headers=headers)
    assert r.status_code == 200
    types = {t["type"] for t in r.json()}
    assert {
        "tracker_summary",
        "goal_progress",
        "recent_entries",
        "analytics_chart",
        "streak_widget",
    } <= types


async def test_add_configure_reorder_remove(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    tid = await _tracker(client, headers)

    # Add two widgets — positions auto-assign 0,1
    r = await client.post(
        "/api/v1/dashboard/widgets",
        json={"widget_type": "tracker_summary", "configuration_json": {"tracker_id": tid}},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    w1 = r.json()
    assert w1["position"] == 0

    r = await client.post(
        "/api/v1/dashboard/widgets",
        json={
            "widget_type": "recent_entries",
            "configuration_json": {"tracker_id": tid, "limit": 10},
        },
        headers=headers,
    )
    w2 = r.json()
    assert w2["position"] == 1

    # Reorder: swap
    r = await client.put(
        "/api/v1/dashboard/widgets/reorder",
        json={"ordered_ids": [w2["id"], w1["id"]]},
        headers=headers,
    )
    assert r.status_code == 200
    positions = {w["id"]: w["position"] for w in r.json()}
    assert positions[w2["id"]] == 0 and positions[w1["id"]] == 1

    # Configure w2
    r = await client.patch(
        f"/api/v1/dashboard/widgets/{w2['id']}",
        json={"configuration_json": {"tracker_id": tid, "limit": 3}},
        headers=headers,
    )
    assert r.json()["configuration_json"]["limit"] == 3

    # Remove w1
    r = await client.delete(
        f"/api/v1/dashboard/widgets/{w1['id']}", headers=headers
    )
    assert r.status_code == 200


async def test_unknown_type_and_bad_config_rejected(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    r = await client.post(
        "/api/v1/dashboard/widgets",
        json={"widget_type": "nonsense", "configuration_json": {}},
        headers=headers,
    )
    assert r.status_code == 422

    # tracker_summary missing tracker_id
    r = await client.post(
        "/api/v1/dashboard/widgets",
        json={"widget_type": "tracker_summary", "configuration_json": {}},
        headers=headers,
    )
    assert r.status_code == 422


async def test_widget_cannot_reference_foreign_tracker(client: AsyncClient) -> None:
    headers_a = {"Authorization": f"Bearer {await _login(client)}"}
    headers_b = {"Authorization": f"Bearer {await _login(client)}"}
    tid_a = await _tracker(client, headers_a)

    r = await client.post(
        "/api/v1/dashboard/widgets",
        json={"widget_type": "tracker_summary", "configuration_json": {"tracker_id": tid_a}},
        headers=headers_b,
    )
    assert r.status_code == 422


async def test_reorder_requires_full_permutation(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    tid = await _tracker(client, headers)
    r = await client.post(
        "/api/v1/dashboard/widgets",
        json={"widget_type": "streak_widget", "configuration_json": {"tracker_id": tid}},
        headers=headers,
    )
    w = r.json()

    # Reorder with an unrelated id → 422
    r = await client.put(
        "/api/v1/dashboard/widgets/reorder",
        json={"ordered_ids": [str(uuid.uuid4())]},
        headers=headers,
    )
    assert r.status_code == 422

    # Correct single-widget reorder works
    r = await client.put(
        "/api/v1/dashboard/widgets/reorder",
        json={"ordered_ids": [w["id"]]},
        headers=headers,
    )
    assert r.status_code == 200
