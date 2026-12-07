import { CheckCircle2, Clock } from "lucide-react";
import { useState } from "react";
import StatusIndicator from "./StatusIndicator";

function formatTimestamp(ts) {
  if (!ts) return "Unknown time";
  const dt = new Date(ts);
  return Number.isNaN(dt.getTime()) ? ts : dt.toLocaleString();
}

export default function AlertCard({ alert, onAcknowledge }) {
  const [busy, setBusy] = useState(false);
  const [ackError, setAckError] = useState(null);

  const severity = (alert.severity || "info").toLowerCase();

  async function handleAcknowledge() {
    if (!onAcknowledge || busy || alert.acknowledged) return;
    setBusy(true);
    setAckError(null);
    try {
      await onAcknowledge(alert.id);
    } catch (err) {
      setAckError(err?.message || "Failed to acknowledge alert.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={`alert-card severity-${severity} ${alert.acknowledged ? "acknowledged" : ""}`}
    >
      <div className="alert-card-top">
        <div className="alert-card-badges">
          <StatusIndicator status={severity} label={severity.toUpperCase()} />
          <span className="alert-type-label">{alert.alert_type}</span>
          <span className="status-pill offline">{alert.device_id}</span>
          {alert.occurrence_count > 1 ? (
            <span className="status-pill info">x{alert.occurrence_count}</span>
          ) : null}
        </div>

        {alert.acknowledged ? (
          <span className="status-pill normal">
            <CheckCircle2 size={13} />
            <span>Acknowledged</span>
          </span>
        ) : onAcknowledge ? (
          <button
            type="button"
            className="ack-btn"
            onClick={handleAcknowledge}
            disabled={busy}
          >
            {busy ? "Saving..." : "Acknowledge"}
          </button>
        ) : null}
      </div>

      <p className="alert-message">{alert.message}</p>

      {ackError ? (
        <div style={{ fontSize: "0.76rem", color: "#dc2626" }}>{ackError}</div>
      ) : null}

      <div className="alert-meta">
        <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
          <Clock size={12} />
          <span>Triggered: {formatTimestamp(alert.last_triggered_at || alert.created_at)}</span>
        </span>
        {alert.acknowledged && alert.acknowledged_at ? (
          <span>
            Ack by {alert.acknowledged_by || "operator"} at {formatTimestamp(alert.acknowledged_at)}
          </span>
        ) : null}
      </div>
    </div>
  );
}
