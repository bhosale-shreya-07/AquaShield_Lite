"""Tests for leak detection, tank monitoring, abnormal flow, deduplication, ack, and disconnection."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Device
from app.utils.helpers import utc_now

BASE_PAYLOAD = {
    "device_id": "aquashield-01",
    "flow_lpm": 1.2,
    "total_litres": 10.0,
    "leak_a": False,
    "leak_b": False,
    "tank_high": False,
    "sensor_status": "ok",
    "uptime_seconds": 100,
}


def test_leak_a_and_leak_b_detection(client: TestClient) -> None:
    res_a = client.post("/api/v1/telemetry", json={**BASE_PAYLOAD, "leak_a": True})
    assert res_a.status_code == 201

    res_b = client.post(
        "/api/v1/telemetry",
        json={**BASE_PAYLOAD, "leak_b": True, "uptime_seconds": 110},
    )
    assert res_b.status_code == 201

    alerts_res = client.get("/api/v1/alerts/active", params={"device_id": "aquashield-01"})
    assert alerts_res.status_code == 200
    items = alerts_res.json()["data"]["items"]
    types = {item["alert_type"]: item for item in items}
    assert "LEAK_A" in types
    assert types["LEAK_A"]["severity"] == "critical"
    assert "LEAK_B" in types
    assert types["LEAK_B"]["severity"] == "critical"


def test_tank_high_detection(client: TestClient) -> None:
    res = client.post("/api/v1/telemetry", json={**BASE_PAYLOAD, "tank_high": True})
    assert res.status_code == 201

    active = client.get("/api/v1/alerts/active").json()["data"]["items"]
    assert len(active) == 1
    assert active[0]["alert_type"] == "TANK_HIGH"
    assert active[0]["severity"] == "warning"


def test_sensor_failure_detection(client: TestClient) -> None:
    res = client.post("/api/v1/telemetry", json={**BASE_PAYLOAD, "sensor_status": "fault"})
    assert res.status_code == 201

    active = client.get("/api/v1/alerts/active").json()["data"]["items"]
    assert any(a["alert_type"] == "SENSOR_FAILURE" and a["severity"] == "critical" for a in active)


def test_isolated_noisy_spike_does_not_trigger_abnormal_flow_alert(client: TestClient) -> None:
    # Establish normal baseline
    for idx in range(4):
        client.post(
            "/api/v1/telemetry",
            json={
                **BASE_PAYLOAD,
                "flow_lpm": 1.0,
                "total_litres": 10.0 + idx * 0.2,
                "uptime_seconds": 100 + idx * 10,
            },
        )

    # Single isolated noisy spike (20.0 L/min)
    client.post(
        "/api/v1/telemetry",
        json={
            **BASE_PAYLOAD,
            "flow_lpm": 20.0,
            "total_litres": 11.0,
            "uptime_seconds": 140,
        },
    )

    # Return to normal
    client.post(
        "/api/v1/telemetry",
        json={
            **BASE_PAYLOAD,
            "flow_lpm": 1.1,
            "total_litres": 11.2,
            "uptime_seconds": 150,
        },
    )

    active = client.get("/api/v1/alerts/active").json()["data"]["items"]
    assert not any(a["alert_type"] == "ABNORMAL_FLOW" for a in active)


def test_continuous_abnormal_flow_triggers_alert(client: TestClient) -> None:
    # Normal baseline readings first
    for idx in range(5):
        client.post(
            "/api/v1/telemetry",
            json={
                **BASE_PAYLOAD,
                "flow_lpm": 1.0,
                "total_litres": 5.0 + idx * 0.2,
                "uptime_seconds": 100 + idx * 10,
            },
        )

    # Sustained high flow (threshold=5.0, min_readings=4, min_duration=15s)
    for idx in range(4):
        client.post(
            "/api/v1/telemetry",
            json={
                **BASE_PAYLOAD,
                "flow_lpm": 9.5,
                "total_litres": 7.0 + idx * 1.5,
                "uptime_seconds": 150 + idx * 10,
            },
        )

    active = client.get("/api/v1/alerts/active").json()["data"]["items"]
    abnormal_alerts = [a for a in active if a["alert_type"] == "ABNORMAL_FLOW"]
    assert len(abnormal_alerts) == 1
    assert abnormal_alerts[0]["severity"] in {"warning", "critical"}


def test_duplicate_alert_prevention(client: TestClient) -> None:
    for idx in range(3):
        client.post(
            "/api/v1/telemetry",
            json={**BASE_PAYLOAD, "leak_a": True, "uptime_seconds": 100 + idx * 5},
        )

    active = client.get("/api/v1/alerts/active", params={"device_id": "aquashield-01"}).json()[
        "data"
    ]["items"]
    leak_a_alerts = [a for a in active if a["alert_type"] == "LEAK_A"]
    assert len(leak_a_alerts) == 1
    assert leak_a_alerts[0]["occurrence_count"] == 3


def test_alert_acknowledgement_and_statistics(client: TestClient) -> None:
    client.post("/api/v1/telemetry", json={**BASE_PAYLOAD, "leak_a": True})
    active = client.get("/api/v1/alerts/active").json()["data"]["items"]
    alert_id = active[0]["id"]

    ack_res = client.post(
        f"/api/v1/alerts/{alert_id}/acknowledge",
        json={"acknowledged_by": "engineer", "note": "Valve shut off"},
    )
    assert ack_res.status_code == 200
    ack_data = ack_res.json()["data"]
    assert ack_data["acknowledged"] is True
    assert ack_data["acknowledged_by"] == "engineer"
    assert ack_data["acknowledgement_note"] == "Valve shut off"

    # Active alerts list should now be empty
    assert client.get("/api/v1/alerts/active").json()["data"]["items"] == []

    # Statistics reflect 1 total, 0 active, 1 acknowledged
    stats = client.get("/api/v1/alerts/statistics").json()["data"]
    assert stats["total_alerts"] == 1
    assert stats["active_alerts"] == 0
    assert stats["acknowledged_alerts"] == 1

    # Nonexistent alert returns 404
    assert client.post("/api/v1/alerts/99999/acknowledge").status_code == 404


def test_device_disconnection_detection_and_recovery(
    client: TestClient, db_session: Session
) -> None:
    client.post("/api/v1/telemetry", json=BASE_PAYLOAD)

    # Simulate ESP32 losing internet for > 30s threshold
    device = db_session.execute(
        select(Device).where(Device.device_id == "aquashield-01")
    ).scalar_one()
    device.last_seen_at = utc_now() - timedelta(seconds=120)
    db_session.commit()

    dev_res = client.get("/api/v1/devices/aquashield-01")
    assert dev_res.status_code == 200
    dev_data = dev_res.json()["data"]
    assert dev_data["is_online"] is False
    assert dev_data["connection_status"] == "offline"

    active_alerts = client.get("/api/v1/alerts/active").json()["data"]["items"]
    assert any(a["alert_type"] == "DEVICE_OFFLINE" for a in active_alerts)

    # Device reconnects by sending fresh telemetry
    client.post("/api/v1/telemetry", json={**BASE_PAYLOAD, "uptime_seconds": 250})
    dev_after = client.get("/api/v1/devices/aquashield-01").json()["data"]
    assert dev_after["is_online"] is True
    assert dev_after["connection_status"] == "online"
