import { CheckCircle2, RotateCcw, Save, Server, Settings as SettingsIcon } from "lucide-react";
import { useState } from "react";
import StatusIndicator from "../components/StatusIndicator";
import {
  loadFrontendSettings,
  resetFrontendSettings,
  saveFrontendSettings,
} from "../services/api";
import { getHealth } from "../services/telemetryService";

export default function Settings() {
  const [form, setForm] = useState(() => loadFrontendSettings());
  const [savedNotice, setSavedNotice] = useState("");
  const [testResult, setTestResult] = useState(null);
  const [testing, setTesting] = useState(false);

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
    setSavedNotice("");
  }

  function handleSave(event) {
    event.preventDefault();
    const saved = saveFrontendSettings(form);
    setForm(saved);
    document.documentElement.setAttribute("data-theme", saved.theme);
    setSavedNotice("Preferences saved and applied.");
  }

  function handleReset() {
    const defaults = resetFrontendSettings();
    setForm(defaults);
    document.documentElement.setAttribute("data-theme", defaults.theme);
    setSavedNotice("Settings restored to defaults.");
  }

  async function handleTestConnection() {
    setTesting(true);
    setTestResult(null);
    saveFrontendSettings(form);
    try {
      const health = await getHealth();
      setTestResult({
        ok: true,
        message: `Connected to ${health.service} v${health.version} (Database: ${health.database})`,
      });
    } catch (err) {
      setTestResult({
        ok: false,
        message: err?.message || "Backend server unavailable. Please check your server connection.",
      });
    } finally {
      setTesting(false);
    }
  }

  return (
    <form onSubmit={handleSave} style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">
              <SettingsIcon size={18} color="#0d9488" />
              <span>Dashboard Preferences</span>
            </h2>
            <div className="card-subtitle">
              Configure API endpoint, polling cadence, theme appearance, and alert display behavior
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" className="icon-button" onClick={handleReset}>
              <RotateCcw size={14} />
              <span>Reset Defaults</span>
            </button>
            <button type="submit" className="icon-button teal">
              <Save size={14} />
              <span>Save Settings</span>
            </button>
          </div>
        </div>

        {savedNotice ? (
          <div className="banner info" style={{ marginBottom: 16 }}>
            <div className="banner-left">
              <CheckCircle2 size={17} />
              <span>{savedNotice}</span>
            </div>
          </div>
        ) : null}

        <div className="setting-row">
          <div>
            <div className="setting-info-title">Backend API Server URL</div>
            <div className="setting-info-desc">
              FastAPI endpoint base URL (defaults to VITE_API_BASE_URL or http://127.0.0.1:8000)
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", width: "100%", maxWidth: 420 }}>
            <input
              type="url"
              className="input"
              style={{ flex: "1 1 200px", minWidth: 0, width: "100%" }}
              value={form.apiBaseUrl}
              onChange={(e) => updateField("apiBaseUrl", e.target.value)}
              required
            />
            <button
              type="button"
              className="icon-button"
              onClick={handleTestConnection}
              disabled={testing}
            >
              <Server size={14} />
              <span>{testing ? "Testing..." : "Test Connection"}</span>
            </button>
          </div>
        </div>

        {testResult ? (
          <div
            className={`banner ${testResult.ok ? "info" : "error"}`}
            style={{ marginTop: 8, marginBottom: 8 }}
          >
            <div className="banner-left">
              <StatusIndicator
                status={testResult.ok ? "online" : "critical"}
                label={testResult.ok ? "SUCCESS" : "FAILED"}
              />
              <span>{testResult.message}</span>
            </div>
          </div>
        ) : null}

        <div className="setting-row">
          <div>
            <div className="setting-info-title">Dashboard Refresh Interval</div>
            <div className="setting-info-desc">
              Automatic telemetry polling frequency for Dashboard and Live Monitoring
            </div>
          </div>
          <select
            className="select"
            value={form.refreshIntervalMs}
            onChange={(e) => updateField("refreshIntervalMs", Number(e.target.value))}
          >
            <option value={3000}>Every 3 seconds</option>
            <option value={4000}>Every 4 seconds</option>
            <option value={5000}>Every 5 seconds</option>
            <option value={10000}>Every 10 seconds</option>
            <option value={30000}>Every 30 seconds</option>
          </select>
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-info-title">Auto-Refresh Polling</div>
            <div className="setting-info-desc">
              Automatically synchronize live sensor metrics in the background
            </div>
          </div>
          <input
            type="checkbox"
            checked={Boolean(form.autoRefreshEnabled)}
            onChange={(e) => updateField("autoRefreshEnabled", e.target.checked)}
            aria-label="Enable automatic polling"
            style={{ width: 18, height: 18, accentColor: "#0d9488" }}
          />
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-info-title">Interface Theme</div>
            <div className="setting-info-desc">
              Choose visual contrast level for the AquaShield Lite dashboard
            </div>
          </div>
          <select
            className="select"
            value={form.theme}
            onChange={(e) => updateField("theme", e.target.value)}
          >
            <option value="light">Clean White (Default)</option>
            <option value="slate">Soft Slate</option>
            <option value="contrast">High Contrast Navy</option>
          </select>
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-info-title">Show Informational Alerts</div>
            <div className="setting-info-desc">
              Include low-severity informational notices in the dashboard alerts widget
            </div>
          </div>
          <input
            type="checkbox"
            checked={Boolean(form.showInfoAlerts)}
            onChange={(e) => updateField("showInfoAlerts", e.target.checked)}
            aria-label="Show informational alerts"
            style={{ width: 18, height: 18, accentColor: "#0d9488" }}
          />
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-info-title">Highlight Critical Alert Banner</div>
            <div className="setting-info-desc">
              Pin a top warning banner on the Dashboard whenever a critical leak alert is active
            </div>
          </div>
          <input
            type="checkbox"
            checked={Boolean(form.highlightCriticalBanner)}
            onChange={(e) => updateField("highlightCriticalBanner", e.target.checked)}
            aria-label="Highlight critical alert banner"
            style={{ width: 18, height: 18, accentColor: "#0d9488" }}
          />
        </div>
      </div>
    </form>
  );
}
