export default function LoadingSpinner({ label = "Loading telemetry data..." }) {
  return (
    <div className="spinner-box" role="status" aria-live="polite">
      <span className="spinner-ring" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
