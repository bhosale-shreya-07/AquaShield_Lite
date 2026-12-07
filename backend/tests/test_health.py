"""Tests for the health check and CORS configuration."""

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "AquaShield Lite backend is healthy"
    assert body["data"]["status"] == "healthy"
    assert body["data"]["database"] == "connected"
    assert body["data"]["total_devices"] == 0
    assert body["data"]["online_devices"] == 0
    assert body["data"]["active_alerts"] == 0


def test_cors_allows_local_vite_frontend(client: TestClient) -> None:
    response = client.options(
        "/api/v1/telemetry",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
