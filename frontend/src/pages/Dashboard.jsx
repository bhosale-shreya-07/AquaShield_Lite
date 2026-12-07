import {
  Activity,
  AlertTriangle,
  BellRing,
  Cpu,
  Droplets,
  Gauge,
  ShieldAlert,
  Waves,
  Wifi,
} from "lucide-react";
import { Link } from "react-router-dom";
import AlertCard from "../components/AlertCard";
import FlowChart from "../components/FlowChart";
import LoadingSpinner from "../components/LoadingSpinner";
import SensorCard from "../components/SensorCard";
import StatCard from "../components/StatCard";
import StatusIndicator from "../components/StatusIndicator";

export default function Dashboard({ telemetryState }) {
  const {
    primaryDevice,
    latestTelemetry,
    statistics,
    flowSeries,
    flowThreshold,
    activeAlerts,
    loading,
    backendOnline,
    settings,
    acknowledgeAlert,
  } = telemetryState;

  if (loading && !latestTelemetry && backendOnline) {
    return <LoadingSpinner label="Loading AquaShield Lite dashboard..." />;
  }

  const hasTelemetry = Boolean(latestTelemetry);
  const deviceOnline = Boolean(primaryDevice?.is_online);

  const leakActive = Boolean(latestTelemetry?.leak_a || latestTelemetry?.leak_b);
  const leakState = !hasTelemetry ? "unknown" : leakActive ? "critical" : "normal";
  const leakLabel = !hasTelemetry
    ? "No Data"
    : latestTelemetry.leak_a && latestTelemetry.leak_b
    ? "Leak A & B"
    : latestTelemetry.leak_a
    ? "Leak A Detected"
    : latestTelemetry.leak_b
    ? "Leak B Detected"
    : "Dry / Normal";

  const tankHigh = Boolean(latestTelemetry?.tank_high);
  const tankState = !hasTelemetry ? "unknown" : tankHigh ? "warning" : "normal";

  const sensorOk = latestTelemetry?.sensor_status === "ok";
  const flowSensorState = !hasTelemetry
    ? "offline"
    : !sensorOk
    ? "critical"
    : latestTelemetry.flow_lpm >= flowThreshold
    ? "warning"
    : "normal";

  const visibleAlerts = settings.showInfoAlerts
    ? activeAlerts
    : activeAlerts.filter((a) => a.severity !== "info");

  const criticalAlerts = activeAlerts.filter((a) => a.severity === "critical");

  return (
    <>
      {settings.highlightCriticalBanner && criticalAlerts.length > 0 ? (
        <div className="banner error" role="alert">
          <div className="banner-left">
            <ShieldAlert size={20} />
            <div>
              <strong>Critical Water Alert Active:</strong> {criticalAlerts[0].message}
            </div>
          </div>
          <Link to="/alerts" className="ack-btn" style={{ backgroundColor: "#dc2626", borderColor: "#dc2626" }}>
            Manage Alerts
          </Link>
        </div>
      ) : null}

      {backendOnline && !hasTelemetry ? (
        <div className="banner info">
          <div className="banner-left">
            <Activity size={18} />
            <span>No sensor data received yet. Check your ESP32 connection.</span>
          </div>
          <Link to="/devices" style={{ fontWeight: 600, fontSize: "0.84rem" }}>
            Device Status
          </Link>
        </div>
      ) : null}

      <section aria-label="Key water monitoring statistics">
        <div className="stats-grid">
          <StatCard
            label="Current Water Flow"
            value={hasTelemetry ? `${Number(latestTelemetry.flow_lpm).toFixed(2)} L/min` : "--"}
            meta={
              statistics
                ? `Avg ${Number(statistics.avg_flow_lpm || 0).toFixed(2)} L/min | Peak ${Number(
                    statistics.max_flow_lpm || 0
                  ).toFixed(2)} L/min`
                : "Awaiting telemetry"
            }
            icon={Gauge}
            variant={flowSensorState === "warning" ? "warning" : "teal"}
            statusNode={
              <StatusIndicator
                status={flowSensorState}
                label={hasTelemetry ? latestTelemetry.sensor_status.toUpperCase() : "NO DATA"}
              />
            }
          />

          <StatCard
            label="Total Water Consumption"
            value={
              statistics && statistics.total_readings > 0
                ? `${Number(statistics.latest_total_litres || 0).toFixed(2)} L`
                : "--"
            }
            meta={
              statistics
                ? `Window delta: ${Number(statistics.estimated_volume_litres || 0).toFixed(2)} L (${
                    statistics.total_readings || 0
                  } readings)`
                : "No consumption records"
            }
            icon={Droplets}
            variant="navy"
          />

          <StatCard
            label="Leak Detection Status"
            value={leakLabel}
            meta={
              hasTelemetry
                ? `Probe A: ${latestTelemetry.leak_a ? "WET" : "DRY"} | Probe B: ${
                    latestTelemetry.leak_b ? "WET" : "DRY"
                  }`
                : "Probes A & B awaiting telemetry"
            }
            icon={ShieldAlert}
            variant={leakActive ? "critical" : "teal"}
            statusNode={<StatusIndicator status={leakState} label={leakActive ? "CRITICAL" : hasTelemetry ? "SAFE" : "NONE"} />}
          />

          <StatCard
            label="Tank Water Level Status"
            value={!hasTelemetry ? "--" : tankHigh ? "High Level" : "Normal Level"}
            meta={!hasTelemetry ? "Float switch awaiting telemetry" : tankHigh ? "Float switch triggered" : "Within safe tank capacity"}
            icon={Waves}
            variant={tankHigh ? "warning" : "teal"}
            statusNode={<StatusIndicator status={tankState} label={!hasTelemetry ? "NONE" : tankHigh ? "HIGH" : "NORMAL"} />}
          />

          <StatCard
            label="Active Alerts"
            value={String(activeAlerts.length)}
            meta={
              criticalAlerts.length > 0
                ? `${criticalAlerts.length} critical alert(s) require attention`
                : "All critical threats cleared"
            }
            icon={BellRing}
            variant={criticalAlerts.length > 0 ? "critical" : activeAlerts.length > 0 ? "warning" : "teal"}
            statusNode={
              <StatusIndicator
                status={criticalAlerts.length > 0 ? "critical" : activeAlerts.length > 0 ? "warning" : "normal"}
                label={activeAlerts.length > 0 ? "ACTIVE" : "CLEAR"}
              />
            }
          />

          <StatCard
            label="ESP32 Device Status"
            value={primaryDevice ? (deviceOnline ? "Online" : "Offline") : "Not Connected"}
            meta={
              primaryDevice
                ? `${primaryDevice.device_id} | Seen ${Math.round(primaryDevice.seconds_since_last_seen)}s ago`
                : "No ESP32 device registered"
            }
            icon={Cpu}
            variant={primaryDevice && !deviceOnline ? "warning" : "navy"}
            statusNode={
              <StatusIndicator
                status={deviceOnline ? "online" : "offline"}
                label={primaryDevice ? (deviceOnline ? "ONLINE" : "OFFLINE") : "OFFLINE"}
              />
            }
          />
        </div>
      </section>

      <section aria-label="Sensor monitoring panel">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">
                <Activity size={18} color="#0d9488" />
                <span>Sensor Monitoring Panel</span>
              </h2>
              <div className="card-subtitle">Hardware health across YF-S201 flow sensor, leak probes, float switch, and ESP32 Wi-Fi</div>
            </div>
            <Link to="/live" style={{ fontSize: "0.82rem", fontWeight: 600, color: "#0d9488" }}>
              Open Live Monitor
            </Link>
          </div>

          <div className="sensor-grid">
            <SensorCard
              name="Water Flow Sensor"
              icon={Gauge}
              statusText={hasTelemetry ? `${Number(latestTelemetry.flow_lpm).toFixed(2)} L/min` : "No reading"}
              state={flowSensorState}
              detail={hasTelemetry ? `YF-S201 status: ${latestTelemetry.sensor_status}` : "Check ESP32 connection"}
              lastUpdate={latestTelemetry?.timestamp}
            />

            <SensorCard
              name="Leak Probe A"
              icon={Droplets}
              statusText={!hasTelemetry ? "No reading" : latestTelemetry.leak_a ? "Leakage Detected" : "Dry / Safe"}
              state={!hasTelemetry ? "offline" : latestTelemetry.leak_a ? "critical" : "normal"}
              detail="Stainless-steel Probe A"
              lastUpdate={latestTelemetry?.timestamp}
            />

            <SensorCard
              name="Leak Probe B"
              icon={Droplets}
              statusText={!hasTelemetry ? "No reading" : latestTelemetry.leak_b ? "Leakage Detected" : "Dry / Safe"}
              state={!hasTelemetry ? "offline" : latestTelemetry.leak_b ? "critical" : "normal"}
              detail="Stainless-steel Probe B"
              lastUpdate={latestTelemetry?.timestamp}
            />

            <SensorCard
              name="Tank Float Switch"
              icon={Waves}
              statusText={!hasTelemetry ? "No reading" : latestTelemetry.tank_high ? "High Level Warning" : "Level Normal"}
              state={!hasTelemetry ? "offline" : latestTelemetry.tank_high ? "warning" : "normal"}
              detail="Overhead tank float sensor"
              lastUpdate={latestTelemetry?.timestamp}
            />

            <SensorCard
              name="ESP32 Connectivity"
              icon={Wifi}
              statusText={primaryDevice ? (deviceOnline ? "Connected (Wi-Fi)" : "Disconnected") : "Awaiting Node"}
              state={deviceOnline ? "normal" : "offline"}
              detail={
                primaryDevice
                  ? `Uptime: ${primaryDevice.last_uptime_seconds}s`
                  : "No active telemetry link"
              }
              lastUpdate={primaryDevice?.last_seen_at}
            />
          </div>
        </div>
      </section>

      <section className="dashboard-split">
        <FlowChart data={flowSeries} thresholdLpm={flowThreshold} />

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">
                <AlertTriangle size={18} color="#d97706" />
                <span>Recent Active Alerts</span>
              </h2>
              <div className="card-subtitle">Real-time hardware and anomaly notifications</div>
            </div>
            <Link to="/alerts" style={{ fontSize: "0.82rem", fontWeight: 600, color: "#0d9488" }}>
              View All
            </Link>
          </div>

          {visibleAlerts.length === 0 ? (
            <div className="empty-state">
              <AlertTriangle size={24} color="#94a3b8" />
              <div>No active alerts at this time.</div>
            </div>
          ) : (
            <div className="alert-list">
              {visibleAlerts.slice(0, 5).map((alert) => (
                <AlertCard key={alert.id} alert={alert} onAcknowledge={acknowledgeAlert} />
              ))}
            </div>
          )}
        </div>
      </section>
    </>
  );
}
