import { Clock, Cpu, RefreshCw, Server, ShieldCheck, WifiOff } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import LoadingSpinner from "../components/LoadingSpinner";
import StatCard from "../components/StatCard";
import StatusIndicator from "../components/StatusIndicator";
import { getDevices, getHealth } from "../services/telemetryService";

function formatDuration(totalSeconds) {
  const sec = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const hrs = Math.floor(sec / 3600);
  const mins = Math.floor((sec % 3600) / 60);
  const rem = sec % 60;
  return `${hrs}h ${mins}m ${rem}s`;
}

export default function DeviceStatus() {
  const [devices, setDevices] = useState([]);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadDevices = useCallback(async (signal) => {
    setLoading(true);
    setError(null);
    try {
      const [devicesData, healthData] = await Promise.all([
        getDevices({ page: 1, page_size: 50 }, signal),
        getHealth(signal),
      ]);
      setDevices(devicesData?.items || []);
      setHealth(healthData || null);
    } catch (err) {
      if (!err?.isCanceled) {
        setError(err?.message || "Backend server unavailable. Please check your server connection.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadDevices(controller.signal);
    return () => controller.abort();
  }, [loadDevices]);

  if (loading) {
    return <LoadingSpinner label="Checking ESP32 device connectivity..." />;
  }

  return (
    <>
      {error ? (
        <div className="banner error">
          <span>{error}</span>
        </div>
      ) : null}

      <div className="stats-grid">
        <StatCard
          label="Backend API Status"
          value={health ? "Connected" : "Unavailable"}
          meta={health ? `${health.service} v${health.version} (${health.database})` : "Check server"}
          icon={Server}
          variant={health ? "teal" : "critical"}
        />
        <StatCard
          label="Registered ESP32 Nodes"
          value={String(devices.length)}
          meta={`Online: ${devices.filter((d) => d.is_online).length} | Offline: ${
            devices.filter((d) => !d.is_online).length
          }`}
          icon={Cpu}
          variant="navy"
        />
        <StatCard
          label="Backend Uptime"
          value={health ? formatDuration(health.uptime_seconds) : "--"}
          meta="Local hardware buzzer stays active offline"
          icon={Clock}
          variant="teal"
        />
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">
              <Cpu size={18} color="#0d9488" />
              <span>ESP32 Hardware Nodes</span>
            </h2>
            <div className="card-subtitle">
              Real-time connectivity, sensor health, uptime, and last telemetry packet per device
            </div>
          </div>

          <button type="button" className="icon-button" onClick={() => loadDevices()}>
            <RefreshCw size={15} />
            <span>Refresh</span>
          </button>
        </div>

        {devices.length === 0 ? (
          <div className="empty-state">
            <WifiOff size={28} color="#94a3b8" />
            <div>No sensor data received yet. Check your ESP32 connection.</div>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            {devices.map((device) => (
              <div
                key={device.device_id}
                style={{
                  border: "1px solid #e2e8f0",
                  borderLeft: `4px solid ${device.is_online ? "#059669" : "#64748b"}`,
                  borderRadius: "10px",
                  padding: "16px",
                  backgroundColor: device.is_online ? "#ffffff" : "#f8fafc",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 12,
                    flexWrap: "wrap",
                    marginBottom: 12,
                  }}
                >
                  <div>
                    <div style={{ fontSize: "1rem", fontWeight: 700, color: "#0f2744" }}>
                      {device.device_id}
                    </div>
                    <div style={{ fontSize: "0.78rem", color: "#64748b" }}>
                      {device.name || "AquaShield ESP32 Node"}
                    </div>
                  </div>

                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <StatusIndicator
                      status={device.is_online ? "online" : "offline"}
                      label={device.is_online ? "ONLINE" : "OFFLINE"}
                    />
                    <StatusIndicator
                      status={device.last_sensor_status === "ok" ? "normal" : "critical"}
                      label={`Sensor: ${device.last_sensor_status}`}
                    />
                    {device.active_alerts_count > 0 ? (
                      <StatusIndicator
                        status="warning"
                        label={`${device.active_alerts_count} Active Alert(s)`}
                      />
                    ) : null}
                  </div>
                </div>

                {!device.is_online ? (
                  <div className="banner warning" style={{ marginBottom: 12 }}>
                    <div className="banner-left">
                      <WifiOff size={17} />
                      <span>
                        Device offline ({Math.round(device.seconds_since_last_seen)}s since last
                        communication). ESP32 local leak detection and active buzzer remain operational.
                      </span>
                    </div>
                  </div>
                ) : null}

                <div className="stats-grid">
                  <div style={{ fontSize: "0.84rem" }}>
                    <div style={{ color: "#64748b", fontSize: "0.75rem" }}>Last Communication</div>
                    <div className="tabular-nums" style={{ fontWeight: 600 }}>
                      {new Date(device.last_seen_at).toLocaleString()} (
                      {Math.round(device.seconds_since_last_seen)}s ago)
                    </div>
                  </div>

                  <div style={{ fontSize: "0.84rem" }}>
                    <div style={{ color: "#64748b", fontSize: "0.75rem" }}>Device Uptime</div>
                    <div className="tabular-nums" style={{ fontWeight: 600 }}>
                      {formatDuration(device.last_uptime_seconds)} ({device.last_uptime_seconds}s)
                    </div>
                  </div>

                  <div style={{ fontSize: "0.84rem" }}>
                    <div style={{ color: "#64748b", fontSize: "0.75rem" }}>Latest Telemetry</div>
                    {device.latest_telemetry ? (
                      <div className="tabular-nums" style={{ fontWeight: 600 }}>
                        {Number(device.latest_telemetry.flow_lpm).toFixed(2)} L/min |{" "}
                        {Number(device.latest_telemetry.total_litres).toFixed(2)} L |{" "}
                        {device.latest_telemetry.leak_a || device.latest_telemetry.leak_b
                          ? "LEAK"
                          : "Dry"}
                      </div>
                    ) : (
                      <div>No telemetry available</div>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="banner info">
        <div className="banner-left">
          <ShieldCheck size={18} />
          <span>
            Offline Safety Design: Even if Wi-Fi or the backend server disconnects, the ESP32 continues
            monitoring Probes A/B, float switch, and YF-S201 locally with its buzzer and LEDs.
          </span>
        </div>
      </div>
    </>
  );
}
