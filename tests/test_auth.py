"""Integration tests for the auth module.

These require a live Postgres + Redis (the docker-compose stack). Run them
against a fresh DB or expect username/email collisions across runs.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


@pytest.fixture
def credentials() -> dict[str, str]:
    suffix = uuid.uuid4().hex[:8]
    return {
        "email": f"alice_{suffix}@example.com",
        "username": f"alice_{suffix}",
        "password": "correct-horse-battery-staple",
    }


async def test_register_login_me_refresh_logout_flow(
    client: AsyncClient,
    credentials: dict[str, str],
) -> None:
    # Register
    r = await client.post("/api/v1/auth/register", json=credentials)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["email"] == credentials["email"]
    assert body["role"] == "user"
    assert body["is_active"] is True

    # Login
    r = await client.post(
        "/api/v1/auth/login",
        json={"identifier": credentials["email"], "password": credentials["password"]},
    )
    assert r.status_code == 200, r.text
    tokens = r.json()
    assert tokens["token_type"] == "bearer"
    access, refresh = tokens["access_token"], tokens["refresh_token"]

    # /me with the access token
    r = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert r.status_code == 200
    assert r.json()["username"] == credentials["username"]

    # Refresh — should rotate to a new pair
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 200, r.text
    new_tokens = r.json()
    assert new_tokens["refresh_token"] != refresh

    # Old refresh token is now revoked
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 401

    # Logout
    r = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert r.status_code == 200


async def test_register_rejects_duplicate_email(
    client: AsyncClient,
    credentials: dict[str, str],
) -> None:
    r1 = await client.post("/api/v1/auth/register", json=credentials)
    assert r1.status_code == 201

    r2 = await client.post(
        "/api/v1/auth/register",
        json={**credentials, "username": credentials["username"] + "x"},
    )
    assert r2.status_code == 409


async def test_login_rejects_bad_password(
    client: AsyncClient,
    credentials: dict[str, str],
) -> None:
    await client.post("/api/v1/auth/register", json=credentials)

    r = await client.post(
        "/api/v1/auth/login",
        json={"identifier": credentials["email"], "password": "wrong"},
    )
    assert r.status_code == 401


async def test_me_requires_bearer_token(client: AsyncClient) -> None:
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401

    r = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert r.status_code == 401
