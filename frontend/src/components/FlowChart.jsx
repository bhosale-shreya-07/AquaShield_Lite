import { Activity } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

function formatShortTime(isoStr) {
  if (!isoStr) return "";
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return isoStr;
  return dt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export default function FlowChart({
  data = [],
  thresholdLpm = 5.0,
  title = "Live Water Flow Rate",
  subtitle = "Real-time flow (L/min) and rolling average from YF-S201",
  height = 300,
}) {
  const chartData = data.map((point) => ({
    ...point,
    timeLabel: formatShortTime(point.timestamp),
  }));

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">
            <Activity size={18} color="#0d9488" />
            <span>{title}</span>
          </h2>
          <div className="card-subtitle">{subtitle}</div>
        </div>
        <span className="status-pill info">Threshold: {thresholdLpm} L/min</span>
      </div>

      {chartData.length === 0 ? (
        <div className="empty-state">
          <Activity size={26} color="#94a3b8" />
          <div>No sensor data received yet. Check your ESP32 connection.</div>
        </div>
      ) : (
        <div className="chart-container" style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
              <defs>
                <linearGradient id="aquaFlowFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#0d9488" stopOpacity={0.28} />
                  <stop offset="95%" stopColor="#0d9488" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                dataKey="timeLabel"
                tick={{ fontSize: 11, fill: "#64748b" }}
                minTickGap={24}
              />
              <YAxis
                tick={{ fontSize: 11, fill: "#64748b" }}
                unit=" L/m"
                width={58}
                domain={[0, "auto"]}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#ffffff",
                  border: "1px solid #e2e8f0",
                  borderRadius: "8px",
                  fontSize: "0.82rem",
                }}
                formatter={(val, name) => [`${Number(val).toFixed(2)} L/min`, name]}
                labelFormatter={(label, payload) => {
                  const fullTs = payload?.[0]?.payload?.timestamp;
                  return fullTs ? new Date(fullTs).toLocaleString() : label;
                }}
              />
              <Legend wrapperStyle={{ fontSize: "0.8rem" }} />
              <ReferenceLine
                y={thresholdLpm}
                stroke="#d97706"
                strokeDasharray="4 4"
                label={{ value: "Alert Threshold", position: "insideTopRight", fill: "#d97706", fontSize: 11 }}
              />
              <Area
                type="monotone"
                dataKey="flow_lpm"
                name="Flow Rate"
                stroke="#0d9488"
                strokeWidth={2.2}
                fill="url(#aquaFlowFill)"
                isAnimationActive={false}
              />
              <Area
                type="monotone"
                dataKey="rolling_avg_lpm"
                name="Rolling Avg"
                stroke="#0f2744"
                strokeWidth={1.8}
                fill="none"
                dot={false}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
