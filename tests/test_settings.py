"""Integration tests for the settings module.

Requires a live Postgres + Redis (the docker-compose stack).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


@pytest.fixture
def credentials() -> dict[str, str]:
    suffix = uuid.uuid4().hex[:8]
    return {
        "email": f"jade_{suffix}@example.com",
        "username": f"jade_{suffix}",
        "password": "correct-horse-battery-staple",
    }


async def _register_login(client: AsyncClient, creds: dict[str, str]) -> str:
    await client.post("/api/v1/auth/register", json=creds)
    r = await client.post(
        "/api/v1/auth/login",
        json={"identifier": creds["email"], "password": creds["password"]},
    )
    return r.json()["access_token"]


@pytest.fixture
async def auth(client: AsyncClient, credentials: dict[str, str]) -> dict:
    token = await _register_login(client, credentials)
    return {"headers": {"Authorization": f"Bearer {token}"}, "creds": credentials}


async def test_get_aggregate_settings_lazy_creates_prefs(
    client: AsyncClient, auth: dict
) -> None:
    r = await client.get("/api/v1/settings", headers=auth["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["theme"] == "system"  # default
    assert body["notifications"]["notify_email"] is True
    assert body["preferences"]["week_start"] == 0
    assert body["profile"]["timezone"] == "UTC"


async def test_update_profile(client: AsyncClient, auth: dict) -> None:
    r = await client.patch(
        "/api/v1/settings/profile",
        json={"display_name": "Jade", "bio": "hi", "timezone": "Europe/Berlin"},
        headers=auth["headers"],
    )
    assert r.status_code == 200
    body = r.json()
    assert body["display_name"] == "Jade"
    assert body["timezone"] == "Europe/Berlin"


async def test_invalid_timezone_rejected(client: AsyncClient, auth: dict) -> None:
    r = await client.patch(
        "/api/v1/settings/profile",
        json={"timezone": "Mars/Phobos"},
        headers=auth["headers"],
    )
    assert r.status_code == 422


async def test_theme_notifications_preferences_roundtrip(
    client: AsyncClient, auth: dict
) -> None:
    h = auth["headers"]

    r = await client.patch("/api/v1/settings/theme", json={"theme": "dark"}, headers=h)
    assert r.json()["theme"] == "dark"

    r = await client.patch(
        "/api/v1/settings/notifications",
        json={"notify_push": True, "notify_email": False},
        headers=h,
    )
    body = r.json()
    assert body["notify_push"] is True and body["notify_email"] is False

    r = await client.patch(
        "/api/v1/settings/preferences",
        json={"language": "de", "week_start": 6, "time_format": "12h"},
        headers=h,
    )
    body = r.json()
    assert body["language"] == "de" and body["week_start"] == 6
    assert body["time_format"] == "12h"


async def test_change_password_requires_current(
    client: AsyncClient, auth: dict
) -> None:
    h = auth["headers"]
    # Wrong current password → 401
    r = await client.put(
        "/api/v1/settings/password",
        json={"current_password": "nope", "new_password": "new-password-123"},
        headers=h,
    )
    assert r.status_code == 401

    # Correct current password → 200
    r = await client.put(
        "/api/v1/settings/password",
        json={
            "current_password": auth["creds"]["password"],
            "new_password": "new-password-123",
        },
        headers=h,
    )
    assert r.status_code == 200

    # New password works for login
    r = await client.post(
        "/api/v1/auth/login",
        json={"identifier": auth["creds"]["email"], "password": "new-password-123"},
    )
    assert r.status_code == 200


async def test_change_email_conflict(
    client: AsyncClient, auth: dict, credentials: dict
) -> None:
    # Register a second user whose email we'll collide with.
    other = {
        "email": f"taken_{uuid.uuid4().hex[:8]}@example.com",
        "username": f"taken_{uuid.uuid4().hex[:8]}",
        "password": "correct-horse-battery-staple",
    }
    await client.post("/api/v1/auth/register", json=other)

    r = await client.put(
        "/api/v1/settings/email",
        json={"current_password": credentials["password"], "new_email": other["email"]},
        headers=auth["headers"],
    )
    assert r.status_code == 409


async def test_change_username(client: AsyncClient, auth: dict, credentials: dict) -> None:
    new_username = f"renamed_{uuid.uuid4().hex[:6]}"
    r = await client.put(
        "/api/v1/settings/username",
        json={"current_password": credentials["password"], "new_username": new_username},
        headers=auth["headers"],
    )
    assert r.status_code == 200
    assert r.json()["username"] == new_username


async def test_settings_require_auth(client: AsyncClient) -> None:
    r = await client.get("/api/v1/settings")
    assert r.status_code == 401
