"""Tests for user registration, login, JWT verification, and route protection."""

from fastapi.testclient import TestClient


def test_register_login_and_me_flow(anon_client: TestClient) -> None:
    register_res = anon_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Sharma",
            "email": "Priya@Example.com",
            "password": "securePass99",
        },
    )
    assert register_res.status_code == 201
    reg_data = register_res.json()["data"]
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["email"] == "priya@example.com"
    assert reg_data["user"]["full_name"] == "Priya Sharma"
    assert "password_hash" not in reg_data["user"]

    # Duplicate email registration must return 409 Conflict
    dup_res = anon_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Duplicate",
            "email": "priya@example.com",
            "password": "anotherPassword",
        },
    )
    assert dup_res.status_code == 409
    assert dup_res.json()["success"] is False

    # Wrong password returns 401
    bad_login = anon_client.post(
        "/api/v1/auth/login",
        json={"email": "priya@example.com", "password": "wrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login issues token
    login_res = anon_client.post(
        "/api/v1/auth/login",
        json={"email": "priya@example.com", "password": "securePass99"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["data"]["access_token"]

    # /auth/me succeeds with valid Bearer token
    me_res = anon_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["data"]["email"] == "priya@example.com"


def test_protected_routes_require_auth_while_esp32_telemetry_stays_open(
    anon_client: TestClient,
) -> None:
    # Protected dashboard endpoints reject unauthenticated callers
    assert anon_client.get("/api/v1/alerts").status_code == 401
    assert anon_client.get("/api/v1/analytics/summary").status_code == 401
    assert anon_client.get("/api/v1/devices").status_code == 401
    assert anon_client.get("/api/v1/telemetry/latest").status_code == 401

    # /health and ESP32 telemetry ingestion remain accessible
    assert anon_client.get("/health").status_code == 200
    esp_res = anon_client.post(
        "/api/v1/telemetry",
        json={
            "device_id": "aquashield-01",
            "flow_lpm": 1.25,
            "total_litres": 4.8,
            "leak_a": False,
            "leak_b": False,
            "tank_high": False,
            "sensor_status": "ok",
            "uptime_seconds": 120,
        },
    )
    assert esp_res.status_code == 201
