export default function StatusIndicator({ status = "normal", label }) {
  const normalized = String(status || "unknown").toLowerCase();
  return (
    <span className={`status-pill ${normalized}`}>
      <span className="status-dot" aria-hidden="true" />
      <span>{label || normalized.toUpperCase()}</span>
    </span>
  );
}
