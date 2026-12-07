"""Tests for analytics endpoints, empty states, usage resets, and optional ML pipeline."""

from fastapi.testclient import TestClient


def test_empty_analytics_results(client: TestClient) -> None:
    summary_res = client.get("/api/v1/analytics/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()["data"]
    assert summary["telemetry"]["total_readings"] == 0
    assert summary["alerts"]["total_alerts"] == 0
    assert summary["devices"]["total_devices"] == 0
    assert summary["ml_status"]["trained"] is False
    assert summary["ml_status"]["available"] is False

    series_res = client.get("/api/v1/analytics/flow-series")
    assert series_res.status_code == 200
    assert series_res.json()["data"]["series"] == []

    usage_res = client.get("/api/v1/analytics/water-usage")
    assert usage_res.status_code == 200
    assert usage_res.json()["data"]["total_consumed_litres"] == 0.0
    assert usage_res.json()["data"]["buckets"] == []

    anomalies_res = client.get("/api/v1/analytics/anomalies")
    assert anomalies_res.status_code == 200
    assert anomalies_res.json()["data"]["items"] == []
    assert anomalies_res.json()["data"]["ml_status"]["trained"] is False


def test_flow_series_and_water_usage_with_counter_reset(client: TestClient) -> None:
    readings = [
        (1.0, 2.0, 10),
        (1.5, 4.0, 20),
        # Simulated ESP32 reboot where total_litres resets back to 0.5
        (1.2, 0.5, 5),
        (1.8, 2.0, 15),
    ]
    for flow, total, uptime in readings:
        res = client.post(
            "/api/v1/telemetry",
            json={
                "device_id": "aquashield-01",
                "flow_lpm": flow,
                "total_litres": total,
                "leak_a": False,
                "leak_b": False,
                "tank_high": False,
                "sensor_status": "ok",
                "uptime_seconds": uptime,
            },
        )
        assert res.status_code == 201

    series_res = client.get("/api/v1/analytics/flow-series", params={"device_id": "aquashield-01"})
    assert series_res.status_code == 200
    series = series_res.json()["data"]["series"]
    assert len(series) == 4
    assert "rolling_avg_lpm" in series[0]
    assert "filtered_flow_lpm" in series[0]

    usage_res = client.get("/api/v1/analytics/water-usage", params={"device_id": "aquashield-01"})
    assert usage_res.status_code == 200
    usage = usage_res.json()["data"]
    # Delta: (4.0 - 2.0) + 0.5 (reset) + (2.0 - 0.5) = 4.0 litres
    assert usage["total_consumed_litres"] == 4.0
    assert usage["counter_resets_detected"] == 1
    assert len(usage["buckets"]) >= 1


def test_ml_model_requires_labelled_data_before_claiming_trained(client: TestClient) -> None:
    # Attempting to train with zero labelled observations must honestly report unavailable
    train_empty = client.post("/api/v1/analytics/model/train")
    assert train_empty.status_code == 200
    assert train_empty.json()["data"]["trained"] is False

    # Collect 50 labelled observations
    for idx in range(50):
        obs_res = client.post(
            "/api/v1/analytics/observations",
            json={
                "device_id": "aquashield-01",
                "flow_lpm": 1.0 + (idx % 5) * 0.1,
                "total_litres": float(idx),
                "rolling_avg_lpm": 1.2,
                "leak_a": False,
                "leak_b": False,
                "tank_high": False,
                "label": "normal",
                "notes": "Baseline calibration",
            },
        )
        assert obs_res.status_code == 201

    train_ready = client.post("/api/v1/analytics/model/train")
    assert train_ready.status_code == 200
    assert train_ready.json()["data"]["trained"] is True
    assert train_ready.json()["data"]["ml_status"]["available"] is True
