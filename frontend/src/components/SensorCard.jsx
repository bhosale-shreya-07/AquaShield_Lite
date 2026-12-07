import StatusIndicator from "./StatusIndicator";

export default function SensorCard({
  name,
  statusText,
  state = "normal",
  lastUpdate,
  icon: Icon,
  detail,
}) {
  const pillLabel =
    state === "critical"
      ? "Critical"
      : state === "warning"
      ? "Warning"
      : state === "offline"
      ? "Offline"
      : "Normal";

  return (
    <div className={`sensor-card status-${state}`}>
      <div className="sensor-card-header">
        <span className="sensor-card-name">
          {Icon ? <Icon size={16} color="#0f2744" /> : null}
          <span>{name}</span>
        </span>
        <StatusIndicator status={state} label={pillLabel} />
      </div>

      <div className="sensor-card-value tabular-nums">{statusText}</div>
      {detail ? <div className="sensor-card-time">{detail}</div> : null}
      <div className="sensor-card-time">
        Updated: {lastUpdate ? new Date(lastUpdate).toLocaleTimeString() : "Awaiting data"}
      </div>
    </div>
  );
}
