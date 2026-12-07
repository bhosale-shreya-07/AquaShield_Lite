import { Download, Droplets, Gauge, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import LoadingSpinner from "../components/LoadingSpinner";
import StatCard from "../components/StatCard";
import { getWaterUsage } from "../services/analyticsService";
import { getTelemetryStatistics } from "../services/telemetryService";

export default function WaterUsage() {
  const [granularity, setGranularity] = useState("hour"); // hour | day
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [usage, setUsage] = useState(null);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadWaterUsage = useCallback(
    async (signal) => {
      setLoading(true);
      setError(null);
      try {
        const startIso = startDate ? new Date(startDate).toISOString() : undefined;
        const endIso = endDate ? new Date(`${endDate}T23:59:59`).toISOString() : undefined;

        const [usageData, statsData] = await Promise.all([
          getWaterUsage(
            {
              granularity,
              start_date: startIso,
              end_date: endIso,
            },
            signal
          ),
          getTelemetryStatistics({ start_date: startIso, end_date: endIso }, signal),
        ]);

        setUsage(usageData);
        setStats(statsData);
      } catch (err) {
        if (!err?.isCanceled) {
          setError(err?.message || "Failed to load water usage data.");
        }
      } finally {
        setLoading(false);
      }
    },
    [granularity, startDate, endDate]
  );

  useEffect(() => {
    const controller = new AbortController();
    loadWaterUsage(controller.signal);
    return () => controller.abort();
  }, [loadWaterUsage]);

  function exportCsv() {
    const buckets = usage?.buckets || [];
    const rows = [
      ["Period Start (UTC)", "Consumed Litres", "Avg Flow (L/min)", "Peak Flow (L/min)", "Readings"],
      ...buckets.map((b) => [
        b.period_start,
        b.consumed_litres,
        b.avg_flow_lpm,
        b.peak_flow_lpm,
        b.readings,
      ]),
    ];
    const csvContent = rows.map((r) => r.join(",")).join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `aquashield-water-usage-${granularity}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  if (loading) {
    return <LoadingSpinner label="Loading water consumption report..." />;
  }

  const buckets = (usage?.buckets || []).map((b) => ({
    ...b,
    label:
      granularity === "hour"
        ? new Date(b.period_start).toLocaleString([], {
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          })
        : new Date(b.period_start).toLocaleDateString([], { month: "short", day: "numeric" }),
  }));

  return (
    <>
      {error ? (
        <div className="banner error">
          <span>{error}</span>
        </div>
      ) : null}

      <div className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div>
            <h2 className="card-title">
              <Droplets size={18} color="#0d9488" />
              <span>Water Consumption Trends</span>
            </h2>
            <div className="card-subtitle">
              Tracks consumed litres over time and accounts for ESP32 meter counter resets
            </div>
          </div>

          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
            <div className="tab-group">
              <button
                type="button"
                className={`tab-btn ${granularity === "hour" ? "active" : ""}`}
                onClick={() => setGranularity("hour")}
              >
                Hourly
              </button>
              <button
                type="button"
                className={`tab-btn ${granularity === "day" ? "active" : ""}`}
                onClick={() => setGranularity("day")}
              >
                Daily
              </button>
            </div>

            <button
              type="button"
              className="icon-button primary"
              onClick={exportCsv}
              disabled={buckets.length === 0}
            >
              <Download size={15} />
              <span>Export CSV</span>
            </button>
          </div>
        </div>

        <div className="filter-bar">
          <div className="form-field">
            <label htmlFor="usage-start">Start Date</label>
            <input
              id="usage-start"
              type="date"
              className="input"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label htmlFor="usage-end">End Date</label>
            <input
              id="usage-end"
              type="date"
              className="input"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
          <button
            type="button"
            className="icon-button"
            onClick={() => {
              setStartDate("");
              setEndDate("");
            }}
          >
            Clear Dates
          </button>
        </div>
      </div>

      <div className="stats-grid">
        <StatCard
          label="Consumed Volume (Delta)"
          value={`${Number(usage?.total_consumed_litres || 0).toFixed(2)} L`}
          meta={`Latest meter total: ${Number(usage?.latest_total_litres || 0).toFixed(2)} L`}
          icon={Droplets}
          variant="navy"
        />
        <StatCard
          label="Average Flow Rate"
          value={`${Number(stats?.avg_flow_lpm || 0).toFixed(2)} L/min`}
          meta={`Min: ${Number(stats?.min_flow_lpm || 0).toFixed(2)} | Max: ${Number(
            stats?.max_flow_lpm || 0
          ).toFixed(2)} L/min`}
          icon={Gauge}
          variant="teal"
        />
        <StatCard
          label="ESP32 Counter Resets"
          value={String(usage?.counter_resets_detected || 0)}
          meta={`${stats?.total_readings || 0} readings analyzed`}
          icon={RefreshCw}
          variant="teal"
        />
      </div>

      {buckets.length === 0 ? (
        <div className="card">
          <div className="empty-state">
            <Droplets size={26} color="#94a3b8" />
            <div>No sensor data received yet. Check your ESP32 connection.</div>
          </div>
        </div>
      ) : (
        <>
          <div className="two-col-grid">
            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Consumed Volume by Period</h2>
              </div>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={buckets}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748b" }} unit=" L" />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "0.8rem" }} />
                    <Bar dataKey="consumed_litres" name="Litres" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Average vs Peak Flow Trend</h2>
              </div>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={buckets}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748b" }} unit=" L/m" />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "0.8rem" }} />
                    <Line
                      type="monotone"
                      dataKey="avg_flow_lpm"
                      name="Avg Flow (L/min)"
                      stroke="#0f2744"
                      strokeWidth={2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="peak_flow_lpm"
                      name="Peak Flow (L/min)"
                      stroke="#d97706"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Usage Breakdown Table</h2>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Period Start</th>
                    <th>Consumed (L)</th>
                    <th>Avg Flow (L/min)</th>
                    <th>Peak Flow (L/min)</th>
                    <th>Readings</th>
                  </tr>
                </thead>
                <tbody className="tabular-nums">
                  {buckets.map((row) => (
                    <tr key={row.period_start}>
                      <td>{new Date(row.period_start).toLocaleString()}</td>
                      <td>{Number(row.consumed_litres).toFixed(2)}</td>
                      <td>{Number(row.avg_flow_lpm).toFixed(2)}</td>
                      <td>{Number(row.peak_flow_lpm).toFixed(2)}</td>
                      <td>{row.readings}</td>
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
