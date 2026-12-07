# AquaShield Lite – Backend API

**AquaShield Lite** is an intelligent IoT-based water leakage detection, flow monitoring, and anomaly detection backend built for an **ESP32** hardware node with a **YF-S201** water flow sensor, two stainless-steel leakage probes, a water tank float switch, active buzzer, and status LEDs.

---

## Table of Contents

1. [Architecture & Features](#1-architecture--features)
2. [Project Structure](#2-project-structure)
3. [Setup & Installation](#3-setup--installation)
4. [Database Initialization](#4-database-initialization)
5. [Running the Server](#5-running-the-server)
6. [API Response Format](#6-api-response-format)
7. [API Endpoints Reference](#7-api-endpoints-reference)
8. [Example Requests](#8-example-requests)
9. [Running Tests](#9-running-tests)
10. [ESP32 Connection Guide](#10-esp32-connection-guide)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. Architecture & Features

- **FastAPI + Uvicorn**: Async-ready REST API with automatic OpenAPI docs (`/docs`, `/redoc`).
- **SQLite + SQLAlchemy 2.0**: Indexed relational schema (`devices`, `telemetry`, `alerts`, `anomaly_events`, `labelled_observations`) using consistent UTC timestamps.
- **Pydantic v2 Validation**: Strict boolean checks for sensor flags, non-negative finite validation for flow/volume/uptime, payload size limits, and structured JSON errors.
- **Intelligent Alert Engine**:
  - **Leak Detection**: Critical `LEAK_A` and `LEAK_B` alerts.
  - **Tank Monitoring**: Warning `TANK_HIGH` alert when the float switch triggers.
  - **Abnormal Water Flow**: Rolling average, baseline comparison, median noise-spike filtering (isolated spikes do not alert), and persistence duration verification.
  - **Sensor Failure**: Flags non-`ok` sensor states and physically implausible YF-S201 readings.
  - **Internet Disconnection**: Tracks `last_seen_at` per ESP32 and raises `DEVICE_OFFLINE` alerts if telemetry stops arriving.
  - **Duplicate Suppression**: Suppresses repeated active/cooldown alerts and increments `occurrence_count`.
- **Modular Anomaly Detection & Optional ML**:
  - Deterministic rule-based detection (moving average, statistical Z-score, flow-with-leak pattern, continuous flow, counter-reset-safe water usage).
  - Optional `scikit-learn` `IsolationForest` that **honestly reports unavailable/untrained** until enough labelled normal/abnormal observations (`ML_MIN_TRAINING_SAMPLES`, default 50) are collected and trained.

---

## 2. Project Structure

```text
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── routers/
│   │   ├── telemetry.py
│   │   ├── alerts.py
│   │   ├── analytics.py
│   │   ├── devices.py
│   │   └── health.py
│   ├── services/
│   │   ├── anomaly_detection.py
│   │   ├── alert_service.py
│   │   ├── telemetry_service.py
│   │   └── analytics_service.py
│   └── utils/
│       ├── validators.py
│       └── helpers.py
├── tests/
│   ├── conftest.py
│   ├── test_telemetry.py
│   ├── test_alerts.py
│   ├── test_analytics.py
│   └── test_health.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 3. Setup & Installation

### Prerequisites

- Python **3.11 or newer**
- `pip` and `venv`

### Windows (PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

> If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or invoke Python directly via `.\.venv\Scripts\python.exe`.

### macOS / Linux (bash/zsh)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

---

## 4. Database Initialization

SQLite tables and indexes are created automatically on server startup via FastAPI's lifespan hook. You can also initialize the SQLite database (`aquashield.db` by default) explicitly:

### Windows (PowerShell)

```powershell
cd backend
.\.venv\Scripts\python.exe -c "from app.database import init_db; init_db(); print('Database initialized')"
```

### macOS / Linux

```bash
cd backend
python3 -c "from app.database import init_db; init_db(); print('Database initialized')"
```

---

## 5. Running the Server

### Windows (PowerShell)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### macOS / Linux

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Once running:
- **API Base URL**: `http://localhost:8000`
- **Interactive Swagger Docs**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

CORS is pre-configured to allow local frontend development at `http://localhost:5173`.

---

## 6. API Response Format

Every endpoint returns a consistent JSON envelope.

### Success Response

```json
{
  "success": true,
  "message": "Telemetry received successfully",
  "data": {
    "id": 1,
    "device_id": "aquashield-01",
    "flow_lpm": 1.25,
    "total_litres": 4.8,
    "leak_a": false,
    "leak_b": false,
    "tank_high": false,
    "sensor_status": "ok",
    "uptime_seconds": 120,
    "timestamp": "2026-12-07T06:26:13Z",
    "alerts_triggered": [],
    "anomalies_detected": []
  }
}
```

### Error Response

```json
{
  "success": false,
  "message": "Request validation failed",
  "data": null,
  "errors": [
    {
      "field": "body.flow_lpm",
      "message": "Value error, flow_lpm cannot be negative",
      "type": "value_error"
    }
  ]
}
```

---

## 7. API Endpoints Reference

### Health
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Check backend health, SQLite connection, device & alert counts |

### Authentication
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Register a new dashboard user account and issue a Bearer JWT |
| `POST` | `/api/v1/auth/login` | Authenticate user credentials and issue a Bearer JWT |
| `GET` | `/api/v1/auth/me` | Return the currently authenticated user profile |
| `POST` | `/api/v1/auth/logout` | Acknowledge session logout |

### Telemetry
| Method | Endpoint | Query Parameters | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/telemetry` | — | Ingest ESP32 telemetry JSON payload |
| `GET` | `/api/v1/telemetry/latest` | `device_id` | Latest reading for one or all devices |
| `GET` | `/api/v1/telemetry/history` | `device_id`, `sensor_status`, `start_date`, `end_date`, `page`, `page_size` | Paginated telemetry history |
| `GET` | `/api/v1/telemetry/statistics` | `device_id`, `start_date`, `end_date` | Aggregated flow, volume, and event counts |

### Alerts
| Method | Endpoint | Query Parameters | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/alerts` | `device_id`, `severity`, `alert_type`, `acknowledged`, `start_date`, `end_date`, `page`, `page_size` | List alerts with filters |
| `GET` | `/api/v1/alerts/active` | `device_id`, `severity`, `page`, `page_size` | List unacknowledged alerts |
| `POST` | `/api/v1/alerts/{alert_id}/acknowledge` | — | Acknowledge an alert (optional `acknowledged_by`, `note` JSON body) |
| `GET` | `/api/v1/alerts/statistics` | `device_id` | Alert counts by severity, type, and status |

### Analytics & ML Readiness
| Method | Endpoint | Query Parameters | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/analytics/summary` | `device_id`, `start_date`, `end_date` | System-wide telemetry, alerts, devices, and ML status |
| `GET` | `/api/v1/analytics/flow-series` | `device_id`, `start_date`, `end_date`, `limit` | Flow series with rolling avg & median noise filter |
| `GET` | `/api/v1/analytics/water-usage` | `device_id`, `start_date`, `end_date`, `granularity` (`hour`\|`day`) | Water consumption buckets handling ESP32 counter resets |
| `GET` | `/api/v1/analytics/anomalies` | `device_id`, `anomaly_type`, `detection_method`, `start_date`, `end_date`, `page`, `page_size` | Anomaly events & ML model availability status |
| `POST` | `/api/v1/analytics/observations` | — | Submit labelled `normal` / `abnormal` observation for future ML training |
| `POST` | `/api/v1/analytics/anomalies/{anomaly_id}/label` | — | Label an existing anomaly event (`normal` or `abnormal`) |
| `POST` | `/api/v1/analytics/model/train` | — | Train Isolation Forest once minimum labelled samples are collected |

### Devices
| Method | Endpoint | Query Parameters | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/devices` | `status` (`online`\|`offline`), `page`, `page_size` | List devices and evaluate connectivity |
| `GET` | `/api/v1/devices/{device_id}` | — | Get detailed device state & latest reading |

---

## 8. Example Requests

### Send Telemetry (PowerShell)

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/telemetry" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{
    "device_id": "aquashield-01",
    "flow_lpm": 1.25,
    "total_litres": 4.8,
    "leak_a": false,
    "leak_b": false,
    "tank_high": false,
    "sensor_status": "ok",
    "uptime_seconds": 120
  }'
```

### Send Telemetry (macOS / Linux `curl`)

```bash
curl -X POST "http://localhost:8000/api/v1/telemetry" \
  -H "Content-Type: application/json" \
  -d '{
    "device_id": "aquashield-01",
    "flow_lpm": 1.25,
    "total_litres": 4.8,
    "leak_a": false,
    "leak_b": false,
    "tank_high": false,
    "sensor_status": "ok",
    "uptime_seconds": 120
  }'
```

### Acknowledge an Alert

```bash
curl -X POST "http://localhost:8000/api/v1/alerts/1/acknowledge" \
  -H "Content-Type: application/json" \
  -d '{"acknowledged_by": "lab-operator", "note": "Checked probe A and dried floor"}'
```

---

## 9. Running Tests

### Windows (PowerShell)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### macOS / Linux

```bash
cd backend
pytest -v
```

---

## 10. ESP32 Connection Guide

1. **Find Your Host Machine Local IP**:
   - Windows: run `ipconfig` and look for your Wi-Fi adapter's `IPv4 Address` (e.g. `192.168.1.42`).
   - macOS/Linux: run `ifconfig` or `ip addr`.
2. **Start Backend on `0.0.0.0:8000`** so LAN devices can reach it, and ensure Windows Defender Firewall allows inbound TCP on port `8000` for your local network.
3. **Configure ESP32 Firmware**:
   - Store Wi-Fi SSID/password securely in ESP32 firmware configuration (never commit credentials to source control).
   - Send HTTP `POST` requests every 5–10 seconds to:
     `http://<HOST_LOCAL_IP>:8000/api/v1/telemetry`
   - Include header `Content-Type: application/json` and exact payload keys:
     `device_id`, `flow_lpm`, `total_litres`, `leak_a`, `leak_b`, `tank_high`, `sensor_status`, `uptime_seconds`.
4. **Offline Safety Guarantee**:
   - Keep leak probe polling, float switch checks, active buzzer triggering, and Red/Green LED indicators running directly inside the ESP32 `loop()` independent of Wi-Fi or HTTP request success. If Wi-Fi drops, the backend marks the device `offline` after `DEVICE_OFFLINE_THRESHOLD_SECONDS` without interrupting local hardware protection.

---

## 11. Troubleshooting

- **ESP32 gets connection timeout**:
  - Verify the server was started with `--host 0.0.0.0` (not `127.0.0.1`).
  - Confirm ESP32 and backend PC are on the same 2.4 GHz Wi-Fi subnet.
  - Check local firewall rules for TCP port `8000`.
- **`422 Unprocessable Entity` from ESP32**:
  - Ensure `leak_a`, `leak_b`, and `tank_high` are JSON booleans (`true`/`false`), not integers (`1`/`0`) or strings (`"true"`).
  - Ensure `flow_lpm`, `total_litres`, and `uptime_seconds` are non-negative.
- **CORS error in browser frontend**:
  - Add your frontend URL to `CORS_ORIGINS` in `.env` (default includes `http://localhost:5173`).
- **Database locked errors**:
  - Ensure only one backend process writes to the same SQLite file at a time; WAL mode is enabled automatically.
