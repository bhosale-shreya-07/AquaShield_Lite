import { ServerCrash } from "lucide-react";
import { Component, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Header from "./components/Header";
import Sidebar from "./components/Sidebar";
import { useTelemetry } from "./hooks/useTelemetry";
import Alerts from "./pages/Alerts";
import Analytics from "./pages/Analytics";
import Dashboard from "./pages/Dashboard";
import DeviceStatus from "./pages/DeviceStatus";
import LiveMonitoring from "./pages/LiveMonitoring";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Settings from "./pages/Settings";
import WaterUsage from "./pages/WaterUsage";
import {
  clearAuthSession,
  getStoredToken,
  getStoredUser,
  loadFrontendSettings,
} from "./services/api";
import { fetchCurrentUser, logoutUser } from "./services/authService";

class AppErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, errorMessage: error?.message || "Unexpected rendering error" };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="page-content">
          <div className="card">
            <h2 className="card-title" style={{ color: "#dc2626" }}>
              Dashboard Rendering Error
            </h2>
            <p style={{ fontSize: "0.9rem", color: "#475569" }}>{this.state.errorMessage}</p>
            <button
              type="button"
              className="icon-button primary"
              onClick={() => window.location.reload()}
            >
              Reload Dashboard
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

const PAGE_TITLES = {
  "/": {
    title: "AquaShield Lite Dashboard",
    subtitle: "Real-time water leakage detection, flow monitoring, and anomaly overview",
  },
  "/live": {
    title: "Live Sensor Monitoring",
    subtitle: "Continuous ESP32 polling stream and sensor health telemetry",
  },
  "/alerts": {
    title: "Alert Management",
    subtitle: "Filter, inspect, and acknowledge hardware and anomaly alerts",
  },
  "/analytics": {
    title: "Water & Anomaly Analytics",
    subtitle: "Consumption patterns, rolling baselines, and anomaly event review",
  },
  "/water-usage": {
    title: "Water Usage Reports",
    subtitle: "Hourly and daily water consumption breakdown with CSV export",
  },
  "/devices": {
    title: "ESP32 Device Status",
    subtitle: "Hardware connectivity, uptime, and sensor diagnostics",
  },
  "/settings": {
    title: "System Settings",
    subtitle: "Configure frontend API target, refresh interval, and display options",
  },
};

function DashboardLayout({ user, onLogout }) {
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [settings, setSettings] = useState(() => loadFrontendSettings());

  const telemetryState = useTelemetry({
    includeFlowSeries: true,
    flowLimit: 40,
    enabled: Boolean(user),
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", settings.theme || "light");
    const onSettingsChanged = (event) => {
      const next = event.detail || loadFrontendSettings();
      setSettings(next);
      document.documentElement.setAttribute("data-theme", next.theme || "light");
    };
    window.addEventListener("aquashield-settings-changed", onSettingsChanged);
    return () => window.removeEventListener("aquashield-settings-changed", onSettingsChanged);
  }, [settings.theme]);

  const meta = PAGE_TITLES[location.pathname] || PAGE_TITLES["/"];
  const anyDeviceOnline = telemetryState.devices.some((d) => d.is_online);

  return (
    <div className="app-shell">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        activeAlertsCount={telemetryState.activeAlerts.length}
        backendOnline={telemetryState.backendOnline}
        user={user}
        onLogout={onLogout}
      />

      <div className="main-wrapper">
        <Header
          title={meta.title}
          subtitle={meta.subtitle}
          onMenuToggle={() => setSidebarOpen((prev) => !prev)}
          backendOnline={telemetryState.backendOnline}
          systemOnline={telemetryState.backendOnline && anyDeviceOnline}
          activeAlerts={telemetryState.activeAlerts}
          onRefresh={telemetryState.refresh}
          isRefreshing={telemetryState.isRefreshing}
          onAcknowledgeAlert={telemetryState.acknowledgeAlert}
          user={user}
          onLogout={onLogout}
        />

        <main className="page-content">
          {!telemetryState.backendOnline ? (
            <div className="banner error" role="alert">
              <div className="banner-left">
                <ServerCrash size={20} />
                <span>Backend server unavailable. Please check your server connection.</span>
              </div>
              <button
                type="button"
                className="icon-button"
                onClick={telemetryState.refresh}
              >
                Retry
              </button>
            </div>
          ) : null}

          <AppErrorBoundary>
            <Routes>
              <Route path="/" element={<Dashboard telemetryState={telemetryState} />} />
              <Route path="/live" element={<LiveMonitoring sharedSettings={settings} />} />
              <Route
                path="/alerts"
                element={<Alerts onAlertsMutated={telemetryState.refresh} />}
              />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/water-usage" element={<WaterUsage />} />
              <Route path="/devices" element={<DeviceStatus />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </AppErrorBoundary>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(() => (getStoredToken() ? getStoredUser() : null));

  useEffect(() => {
    const settings = loadFrontendSettings();
    document.documentElement.setAttribute("data-theme", settings.theme || "light");

    const onAuthChange = (event) => {
      setUser(event.detail?.user || null);
    };
    window.addEventListener("aquashield-auth-changed", onAuthChange);

    if (getStoredToken()) {
      const controller = new AbortController();
      fetchCurrentUser(controller.signal)
        .then((profile) => {
          setUser(profile);
        })
        .catch((err) => {
          if (!err?.isCanceled && err?.status === 401) {
            clearAuthSession({ expired: true });
          }
        });
      return () => {
        window.removeEventListener("aquashield-auth-changed", onAuthChange);
        controller.abort();
      };
    }

    return () => window.removeEventListener("aquashield-auth-changed", onAuthChange);
  }, []);

  async function handleLogout() {
    await logoutUser();
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/login"
          element={user ? <Navigate to="/" replace /> : <Login />}
        />
        <Route
          path="/register"
          element={user ? <Navigate to="/" replace /> : <Register />}
        />
        <Route
          path="/*"
          element={
            user ? (
              <DashboardLayout user={user} onLogout={handleLogout} />
            ) : (
              <Navigate to="/login" replace />
            )
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
