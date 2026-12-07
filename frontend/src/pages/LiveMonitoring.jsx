import { Activity, Clock, Cpu, Droplets, Gauge, Waves, Wifi } from "lucide-react";
import { useEffect, useState } from "react";
import FlowChart from "../components/FlowChart";
import LoadingSpinner from "../components/LoadingSpinner";
import SensorCard from "../components/SensorCard";
import StatCard from "../components/StatCard";
import StatusIndicator from "../components/StatusIndicator";
import { useTelemetry } from "../hooks/useTelemetry";
import { getTelemetryHistory } from "../services/telemetryService";

export default function LiveMonitoring({ sharedSettings }) {
  const [selectedDeviceId, setSelectedDeviceId] = useState("");
  const [recentRows, setRecentRows] = useState([]);

  const pollInterval = Math.min(Math.max(sharedSettings?.refreshIntervalMs || 4000, 3000), 5000);

  const {
    devices,
    primaryDevice,
    latestTelemetry,
    flowSeries,
    flowThreshold,
    loading,
    isRefreshing,
    backendOnline,
    lastUpdated,
    refresh,
  } = useTelemetry({
    deviceId: selectedDeviceId || undefined,
    intervalMs: pollInterval,
    includeFlowSeries: true,
    flowLimit: 30,
  });

  useEffect(() => {
    const controller = new AbortController();
    getTelemetryHistory(
      { device_id: selectedDeviceId || undefined, page: 1, page_size: 8 },
      controller.signal
    )
      .then((data) => {
        setRecentRows(data?.items || []);
      })
      .catch((err) => {
        if (!err?.isCanceled) {
          setRecentRows([]);
        }
      });
    return () => controller.abort();
  }, [selectedDeviceId, lastUpdated]);

  if (loading && !latestTelemetry && backendOnline) {
    return <LoadingSpinner label="Connecting to live telemetry stream..." />;
  }

  const hasData = Boolean(latestTelemetry);
  const isOnline = Boolean(primaryDevice?.is_online);

  return (
    <>
      <div className="card">
        <div className="card-header" style={{ marginBottom: 0, flexWrap: "wrap" }}>
          <div>
            <h2 className="card-title">
              <Activity size={18} color="#0d9488" />
              <span>Live Sensor Telemetry Stream</span>
            </h2>
            <div className="card-subtitle">
              Polling every {(pollInterval / 1000).toFixed(1)}s with automatic overlap protection
              {lastUpdated ? ` | Last synced ${lastUpdated.toLocaleTimeString()}` : ""}
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <select
              className="select"
              aria-label="Select ESP32 device"
              value={selectedDeviceId}
              onChange={(e) => setSelectedDeviceId(e.target.value)}
            >
              <option value="">All / Primary Device</option>
              {devices.map((dev) => (
                <option key={dev.device_id} value={dev.device_id}>
                  {dev.device_id} ({dev.connection_status})
                </option>
              ))}
            </select>

            <StatusIndicator
              status={isRefreshing ? "info" : isOnline ? "online" : "offline"}
              label={isRefreshing ? "Syncing..." : isOnline ? "Live Link Active" : "Device Offline"}
            />

            <button type="button" className="icon-button teal" onClick={refresh}>
              Sync Now
            </button>
          </div>
        </div>
      </div>

      {!hasData ? (
        <div className="card">
          <div className="empty-state">
            <Activity size={28} color="#94a3b8" />
            <div>No sensor data received yet. Check your ESP32 connection.</div>
          </div>
        </div>
      ) : (
        <>
          <div className="stats-grid">
            <StatCard
              label="Current Flow Rate"
              value={`${Number(latestTelemetry.flow_lpm).toFixed(2)} L/min`}
              meta={`Sensor status: ${latestTelemetry.sensor_status}`}
              icon={Gauge}
              variant={latestTelemetry.flow_lpm >= flowThreshold ? "warning" : "teal"}
            />
            <StatCard
              label="Total Litres Consumed"
              value={`${Number(latestTelemetry.total_litres).toFixed(2)} L`}
              meta={`Device ID: ${latestTelemetry.device_id}`}
              icon={Droplets}
              variant="navy"
            />
            <StatCard
              label="Latest Sensor Update"
              value={new Date(latestTelemetry.timestamp).toLocaleTimeString()}
              meta={`Uptime: ${latestTelemetry.uptime_seconds}s`}
              icon={Clock}
              variant="teal"
            />
          </div>

          <div className="sensor-grid">
            <SensorCard
              name="Flow Rate (YF-S201)"
              icon={Gauge}
              statusText={`${Number(latestTelemetry.flow_lpm).toFixed(2)} L/min`}
              state={
                latestTelemetry.sensor_status !== "ok"
                  ? "critical"
                  : latestTelemetry.flow_lpm >= flowThreshold
                  ? "warning"
                  : "normal"
              }
              lastUpdate={latestTelemetry.timestamp}
            />
            <SensorCard
              name="Leak Probe A"
              icon={Droplets}
              statusText={latestTelemetry.leak_a ? "WET (Leak Detected)" : "DRY (Normal)"}
              state={latestTelemetry.leak_a ? "critical" : "normal"}
              lastUpdate={latestTelemetry.timestamp}
            />
            <SensorCard
              name="Leak Probe B"
              icon={Droplets}
              statusText={latestTelemetry.leak_b ? "WET (Leak Detected)" : "DRY (Normal)"}
              state={latestTelemetry.leak_b ? "critical" : "normal"}
              lastUpdate={latestTelemetry.timestamp}
            />
            <SensorCard
              name="Tank Float Switch"
              icon={Waves}
              statusText={latestTelemetry.tank_high ? "HIGH LEVEL" : "NORMAL"}
              state={latestTelemetry.tank_high ? "warning" : "normal"}
              lastUpdate={latestTelemetry.timestamp}
            />
            <SensorCard
              name="Device Communication"
              icon={Wifi}
              statusText={isOnline ? "Online" : "Offline"}
              state={isOnline ? "normal" : "offline"}
              detail={
                primaryDevice
                  ? `${Math.round(primaryDevice.seconds_since_last_seen)}s since last packet`
                  : undefined
              }
              lastUpdate={primaryDevice?.last_seen_at}
            />
          </div>

          <FlowChart
            data={flowSeries}
            thresholdLpm={flowThreshold}
            title="Real-Time Flow Trend"
            subtitle="Auto-updating chart from latest telemetry readings"
          />

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">
                <Cpu size={18} color="#0f2744" />
                <span>Latest Telemetry Packets</span>
              </h2>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Timestamp (Local)</th>
                    <th>Device</th>
                    <th>Flow (L/min)</th>
                    <th>Total (L)</th>
                    <th>Probe A</th>
                    <th>Probe B</th>
                    <th>Tank High</th>
                    <th>Health</th>
                    <th>Uptime</th>
                  </tr>
                </thead>
                <tbody className="tabular-nums">
                  {recentRows.map((row) => (
                    <tr key={row.id}>
                      <td>{new Date(row.timestamp).toLocaleString()}</td>
                      <td>{row.device_id}</td>
                      <td>{Number(row.flow_lpm).toFixed(2)}</td>
                      <td>{Number(row.total_litres).toFixed(2)}</td>
                      <td>
                        <StatusIndicator status={row.leak_a ? "critical" : "normal"} label={row.leak_a ? "LEAK" : "DRY"} />
                      </td>
                      <td>
                        <StatusIndicator status={row.leak_b ? "critical" : "normal"} label={row.leak_b ? "LEAK" : "DRY"} />
                      </td>
                      <td>
                        <StatusIndicator status={row.tank_high ? "warning" : "normal"} label={row.tank_high ? "HIGH" : "OK"} />
                      </td>
                      <td>{row.sensor_status}</td>
                      <td>{row.uptime_seconds}s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </>
  );
}
