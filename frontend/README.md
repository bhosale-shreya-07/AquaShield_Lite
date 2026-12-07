# AquaShield Lite – Frontend Dashboard

A responsive React + Vite IoT water monitoring dashboard for **AquaShield Lite**, connecting to the FastAPI backend to monitor real-time ESP32 telemetry, water flow graphs, tank float status, leak probes A/B, active alerts, and water consumption analytics.

---

## Features

- **Authentication (`/login`, `/register`)**: User registration and sign-in backed by JWT Bearer authentication, password visibility toggles, and session logout.
- **Dashboard Overview**: 6 live KPI cards, 5 hardware sensor cards, Recharts live water flow graph with rolling average and alert threshold, and recent active alerts with one-click acknowledgement.
- **Live Monitoring (`/live`)**: Dedicated polling stream (3–5s interval) with overlap protection, request cancellation, device selector, and live packet table.
- **Alert Management (`/alerts`)**: Tabs (`All`, `Active`, `Acknowledged`), severity filter, date range filter, search bar, pagination, and backend-synced alert acknowledgement.
- **Analytics (`/analytics`) & Water Usage (`/water-usage`)**: Hourly/daily/weekly consumption charts, flow trend charts, anomaly events with ML readiness indicator, event labelling, and CSV export.
- **Device Status (`/devices`)**: ESP32 connectivity state, last communication timestamp, uptime, sensor health, and offline-resilience details.
- **Settings (`/settings`)**: Configurable API URL with live connection test, refresh interval, theme preference, and alert display toggles.

---

## Setup & Installation

### Prerequisites

- **Node.js 18+** and **npm**
- Running **AquaShield Lite Backend** (`http://127.0.0.1:8000`)

### Windows (PowerShell)

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

### macOS / Linux

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

The frontend runs on `http://localhost:5173`.

---

## Production Build

```bash
cd frontend
npm run build
npm run preview
```

---

## Running Backend & Frontend Simultaneously

Open two terminal windows:

1. **Terminal 1 (Backend)**:
   - Windows PowerShell:
     ```powershell
     cd backend
     .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
     ```
   - macOS/Linux:
     ```bash
     cd backend
     source .venv/bin/activate
     uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
     ```

2. **Terminal 2 (Frontend)**:
   ```bash
   cd frontend
   npm run dev
   ```

Then open `http://localhost:5173` in your browser.
