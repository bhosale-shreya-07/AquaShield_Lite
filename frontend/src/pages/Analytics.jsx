import { BarChart3, BrainCircuit, Download, Droplets, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import FlowChart from "../components/FlowChart";
import LoadingSpinner from "../components/LoadingSpinner";
import StatCard from "../components/StatCard";
import StatusIndicator from "../components/StatusIndicator";
import {
  getAnalyticsSummary,
  getAnomalies,
  getFlowSeries,
  getWaterUsage,
  labelAnomalyEvent,
} from "../services/analyticsService";

function exportUsageToCsv(buckets, summary, periodMode) {
  const lines = [
    ["AquaShield Lite Analytics Export", `Period=${periodMode}`],
    ["Total Consumed (L)", summary?.telemetry?.estimated_volume_litres ?? 0],
    ["Average Flow (L/min)", summary?.telemetry?.avg_flow_lpm ?? 0],
    ["Max Flow (L/min)", summary?.telemetry?.max_flow_lpm ?? 0],
    ["Total Anomalies", summary?.anomalies?.total_anomalies ?? 0],
    [],
    ["Period Start (UTC)", "Consumed Litres", "Average Flow (L/min)", "Peak Flow (L/min)", "Readings"],
    ...buckets.map((b) => [
      b.period_start,
      b.consumed_litres,
      b.avg_flow_lpm,
      b.peak_flow_lpm,
      b.readings,
    ]),
  ];
  const csv = lines.map((row) => row.join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `aquashield-analytics-${periodMode}-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

export default function Analytics() {
  const [periodMode, setPeriodMode] = useState("hour"); // hour | day | week
  const [summary, setSummary] = useState(null);
  const [usage, setUsage] = useState(null);
  const [flowSeriesData, setFlowSeriesData] = useState({ series: [], threshold_lpm: 5.0 });
  const [anomaliesData, setAnomaliesData] = useState({ items: [], ml_status: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadAnalytics = useCallback(
    async (signal) => {
      setLoading(true);
      setError(null);
      try {
        const now = new Date();
        const startDate =
          periodMode === "week"
            ? new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000).toISOString()
            : undefined;
        const granularity = periodMode === "hour" ? "hour" : "day";

        const [summaryRes, usageRes, flowRes, anomalyRes] = await Promise.all([
          getAnalyticsSummary({ start_date: startDate }, signal),
          getWaterUsage({ start_date: startDate, granularity }, signal),
          getFlowSeries({ start_date: startDate, limit: 150 }, signal),
          getAnomalies({ start_date: startDate, page: 1, page_size: 25 }, signal),
        ]);

        setSummary(summaryRes);
        setUsage(usageRes);
        setFlowSeriesData(flowRes || { series: [], threshold_lpm: 5.0 });
        setAnomaliesData(anomalyRes || { items: [], ml_status: null });
      } catch (err) {
        if (!err?.isCanceled) {
          setError(err?.message || "Failed to load analytics.");
        }
      } finally {
        setLoading(false);
      }
    },
    [periodMode]
  );

  useEffect(() => {
    const controller = new AbortController();
    loadAnalytics(controller.signal);
    return () => controller.abort();
  }, [loadAnalytics]);

  async function handleLabelAnomaly(anomalyId, label) {
    try {
      const updated = await labelAnomalyEvent(anomalyId, { label });
      setAnomaliesData((prev) => ({
        ...prev,
        items: prev.items.map((item) => (item.id === anomalyId ? updated : item)),
      }));
    } catch (err) {
      setError(err?.message || "Failed to label anomaly event.");
    }
  }

  if (loading) {
    return <LoadingSpinner label="Computing water analytics and anomaly metrics..." />;
  }

  const buckets = usage?.buckets || [];
  const chartBuckets = buckets.map((b) => ({
    ...b,
    label:
      periodMode === "hour"
        ? new Date(b.period_start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
        : new Date(b.period_start).toLocaleDateString([], { month: "short", day: "numeric" }),
  }));

  const mlStatus = anomaliesData?.ml_status || summary?.ml_status;

  return (
    <>
      {error ? (
        <div className="banner error">
          <span>{error}</span>
        </div>
      ) : null}

      <div className="card">
        <div className="card-header" style={{ marginBottom: 0, flexWrap: "wrap" }}>
          <div>
            <h2 className="card-title">
              <BarChart3 size={18} color="#0d9488" />
              <span>Water Usage & Anomaly Analytics</span>
            </h2>
            <div className="card-subtitle">
              Real historical aggregations calculated strictly from persisted SQLite telemetry
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <div className="tab-group" role="tablist" aria-label="Aggregation period">
              {[
                { id: "hour", label: "Hourly" },
                { id: "day", label: "Daily" },
                { id: "week", label: "Weekly (7d)" },
              ].map((m) => (
                <button
                  key={m.id}
                  type="button"
                  role="tab"
                  aria-selected={periodMode === m.id}
                  className={`tab-btn ${periodMode === m.id ? "active" : ""}`}
                  onClick={() => setPeriodMode(m.id)}
                >
                  {m.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              className="icon-button primary"
              onClick={() => exportUsageToCsv(buckets, summary, periodMode)}
              disabled={buckets.length === 0}
            >
              <Download size={15} />
              <span>Export CSV</span>
            </button>
          </div>
        </div>
      </div>

      <div className="stats-grid">
        <StatCard
          label="Estimated Consumption"
          value={`${Number(usage?.total_consumed_litres || 0).toFixed(2)} L`}
          meta={`Counter resets handled: ${usage?.counter_resets_detected || 0}`}
          icon={Droplets}
          variant="navy"
        />
        <StatCard
          label="Average / Peak Flow"
          value={`${Number(summary?.telemetry?.avg_flow_lpm || 0).toFixed(2)} L/min`}
          meta={`Peak: ${Number(summary?.telemetry?.max_flow_lpm || 0).toFixed(2)} L/min`}
          icon={BarChart3}
          variant="teal"
        />
        <StatCard
          label="Recorded Anomalies"
          value={String(summary?.anomalies?.total_anomalies || 0)}
          meta={`${summary?.telemetry?.total_readings || 0} total telemetry readings`}
          icon={ShieldAlert}
          variant={(summary?.anomalies?.total_anomalies || 0) > 0 ? "warning" : "teal"}
        />
      </div>

      {mlStatus ? (
        <div className="banner info">
          <div className="banner-left">
            <BrainCircuit size={18} />
            <div>
              <strong>Anomaly Intelligence ({mlStatus.model_type}):</strong> {mlStatus.message}
            </div>
          </div>
          <StatusIndicator
            status={mlStatus.available ? "online" : "info"}
            label={mlStatus.available ? "ML Active" : "Rule-Based Active"}
          />
        </div>
      ) : null}

      <div className="two-col-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Water Consumption Breakdown</h2>
              <div className="card-subtitle">
                {periodMode === "hour"
                  ? "Litres consumed per hour"
                  : periodMode === "day"
                  ? "Litres consumed per day"
                  : "7-day daily water consumption"}
              </div>
            </div>
          </div>

          {chartBuckets.length === 0 ? (
            <div className="empty-state">
              <Droplets size={24} color="#94a3b8" />
              <div>No sensor data received yet. Check your ESP32 connection.</div>
            </div>
          ) : (
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartBuckets}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#64748b" }} unit=" L" />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "0.8rem" }} />
                  <Bar
                    dataKey="consumed_litres"
                    name="Consumed (L)"
                    fill="#0f2744"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <FlowChart
          data={flowSeriesData.series || []}
          thresholdLpm={flowSeriesData.threshold_lpm || 5.0}
          title="Historical Flow & Rolling Baseline"
          subtitle="Filtered and rolling-average flow patterns"
        />
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Abnormal Flow & Anomaly Events</h2>
            <div className="card-subtitle">
              Label events as Normal or Abnormal to build the verified dataset for Isolation Forest training
            </div>
          </div>
        </div>

        {(anomaliesData.items || []).length === 0 ? (
          <div className="empty-state">
            <ShieldAlert size={24} color="#94a3b8" />
            <div>No anomaly events recorded in this period.</div>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Device</th>
                  <th>Type</th>
                  <th>Method</th>
                  <th>Flow / Rolling</th>
                  <th>Severity</th>
                  <th>Description</th>
                  <th>ML Label</th>
                </tr>
              </thead>
              <tbody>
                {anomaliesData.items.map((ev) => (
                  <tr key={ev.id}>
                    <td className="tabular-nums">{new Date(ev.created_at).toLocaleString()}</td>
                    <td>{ev.device_id}</td>
                    <td>{ev.anomaly_type}</td>
                    <td>{ev.detection_method}</td>
                    <td className="tabular-nums">
                      {Number(ev.flow_lpm).toFixed(2)} / {Number(ev.rolling_avg_lpm).toFixed(2)} L/m
                    </td>
                    <td>
                      <StatusIndicator status={ev.severity} label={ev.severity.toUpperCase()} />
                    </td>
                    <td style={{ maxWidth: 320 }}>{ev.description}</td>
                    <td>
                      {ev.label ? (
                        <StatusIndicator
                          status={ev.label === "normal" ? "normal" : "warning"}
                          label={ev.label.toUpperCase()}
                        />
                      ) : (
                        <div style={{ display: "flex", gap: 6 }}>
                          <button
                            type="button"
                            className="icon-button"
                            style={{ height: 28, padding: "0 8px", fontSize: "0.74rem" }}
                            onClick={() => handleLabelAnomaly(ev.id, "normal")}
                          >
                            Normal
                          </button>
                          <button
                            type="button"
                            className="icon-button"
                            style={{ height: 28, padding: "0 8px", fontSize: "0.74rem" }}
                            onClick={() => handleLabelAnomaly(ev.id, "abnormal")}
                          >
                            Abnormal
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
