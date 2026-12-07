"""Tests for telemetry ingestion, validation, persistence, and statistics."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Device, Telemetry


VALID_PAYLOAD = {
    "device_id": "aquashield-01",
    "flow_lpm": 1.25,
    "total_litres": 4.8,
    "leak_a": False,
    "leak_b": False,
    "tank_high": False,
    "sensor_status": "ok",
    "uptime_seconds": 120,
}


def test_valid_telemetry_ingestion_and_response_format(client: TestClient) -> None:
    response = client.post("/api/v1/telemetry", json=VALID_PAYLOAD)
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Telemetry received successfully"

    data = body["data"]
    assert data["device_id"] == "aquashield-01"
    assert data["flow_lpm"] == 1.25
    assert data["total_litres"] == 4.8
    assert data["leak_a"] is False
    assert data["leak_b"] is False
    assert data["tank_high"] is False
    assert data["sensor_status"] == "ok"
    assert data["uptime_seconds"] == 120
    assert data["timestamp"].endswith("Z") or "+" in data["timestamp"]
    assert data["alerts_triggered"] == []


def test_negative_flow_and_volume_rejected(client: TestClient) -> None:
    bad_flow = {**VALID_PAYLOAD, "flow_lpm": -0.5}
    res_flow = client.post("/api/v1/telemetry", json=bad_flow)
    assert res_flow.status_code == 422
    assert res_flow.json()["success"] is False

    bad_volume = {**VALID_PAYLOAD, "total_litres": -10.0}
    res_vol = client.post("/api/v1/telemetry", json=bad_volume)
    assert res_vol.status_code == 422
    assert res_vol.json()["success"] is False

    bad_uptime = {**VALID_PAYLOAD, "uptime_seconds": -1}
    res_up = client.post("/api/v1/telemetry", json=bad_uptime)
    assert res_up.status_code == 422


def test_invalid_telemetry_types_and_missing_fields_rejected(client: TestClient) -> None:
    # Non-boolean sensor state (integer 1 or string "true" must fail strict boolean validation)
    non_bool = {**VALID_PAYLOAD, "leak_a": "true"}
    assert client.post("/api/v1/telemetry", json=non_bool).status_code == 422

    int_bool = {**VALID_PAYLOAD, "tank_high": 1}
    assert client.post("/api/v1/telemetry", json=int_bool).status_code == 422

    # Missing required field
    incomplete = {k: v for k, v in VALID_PAYLOAD.items() if k != "flow_lpm"}
    assert client.post("/api/v1/telemetry", json=incomplete).status_code == 422

    # Invalid device_id characters
    bad_device = {**VALID_PAYLOAD, "device_id": "invalid device!"}
    assert client.post("/api/v1/telemetry", json=bad_device).status_code == 422

    # Malformed JSON body
    malformed = client.post(
        "/api/v1/telemetry",
        content="{bad json",
        headers={"Content-Type": "application/json"},
    )
    assert malformed.status_code == 422
    assert malformed.json()["success"] is False


def test_database_persistence_across_sessions(
    client: TestClient, db_session_factory
) -> None:
    res = client.post("/api/v1/telemetry", json=VALID_PAYLOAD)
    assert res.status_code == 201

    # Open a brand-new SQLAlchemy session against the SQLite file to verify persistence
    fresh_db: Session = db_session_factory()
    try:
        device = fresh_db.execute(
            select(Device).where(Device.device_id == "aquashield-01")
        ).scalar_one_or_none()
        assert device is not None
        assert device.is_online is True

        rows = fresh_db.execute(
            select(Telemetry).where(Telemetry.device_id == "aquashield-01")
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].flow_lpm == 1.25
        assert rows[0].total_litres == 4.8
    finally:
        fresh_db.close()


def test_telemetry_latest_history_and_statistics(client: TestClient) -> None:
    for idx, (flow, total) in enumerate([(1.0, 1.0), (2.0, 2.5), (3.0, 4.5)]):
        payload = {
            **VALID_PAYLOAD,
            "flow_lpm": flow,
            "total_litres": total,
            "uptime_seconds": 100 + idx * 10,
        }
        assert client.post("/api/v1/telemetry", json=payload).status_code == 201

    latest_res = client.get("/api/v1/telemetry/latest", params={"device_id": "aquashield-01"})
    assert latest_res.status_code == 200
    assert latest_res.json()["data"]["flow_lpm"] == 3.0

    history_res = client.get(
        "/api/v1/telemetry/history",
        params={"device_id": "aquashield-01", "page": 1, "page_size": 2},
    )
    assert history_res.status_code == 200
    hist_data = history_res.json()["data"]
    assert len(hist_data["items"]) == 2
    assert hist_data["pagination"]["total"] == 3
    assert hist_data["pagination"]["total_pages"] == 2

    stats_res = client.get("/api/v1/telemetry/statistics", params={"device_id": "aquashield-01"})
    assert stats_res.status_code == 200
    stats = stats_res.json()["data"]
    assert stats["total_readings"] == 3
    assert stats["avg_flow_lpm"] == 2.0
    assert stats["min_flow_lpm"] == 1.0
    assert stats["max_flow_lpm"] == 3.0
    assert stats["estimated_volume_litres"] == 3.5
