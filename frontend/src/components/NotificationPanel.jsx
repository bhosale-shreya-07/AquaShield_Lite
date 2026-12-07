import { CheckCircle2, X } from "lucide-react";
import { Link } from "react-router-dom";
import StatusIndicator from "./StatusIndicator";

export default function NotificationPanel({ alerts = [], onClose, onAcknowledge }) {
  return (
    <div className="notification-panel" role="dialog" aria-label="Active notifications">
      <div className="notification-panel-header">
        <span>Active Notifications ({alerts.length})</span>
        <button
          type="button"
          className="icon-button"
          style={{ height: 28, padding: "0 6px" }}
          onClick={onClose}
          aria-label="Close notifications"
        >
          <X size={15} />
        </button>
      </div>

      <div className="notification-panel-body">
        {alerts.length === 0 ? (
          <div className="empty-state" style={{ padding: "18px 10px" }}>
            <CheckCircle2 size={22} color="#059669" />
            <div>No active unacknowledged alerts.</div>
          </div>
        ) : (
          alerts.slice(0, 6).map((alert) => (
            <div
              key={alert.id}
              style={{
                border: "1px solid #e2e8f0",
                borderRadius: "8px",
                padding: "10px",
                backgroundColor: "#f8fafc",
                display: "flex",
                flexDirection: "column",
                gap: "6px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <StatusIndicator status={alert.severity} label={alert.alert_type} />
                {onAcknowledge ? (
                  <button
                    type="button"
                    className="ack-btn"
                    style={{ padding: "3px 8px", fontSize: "0.72rem" }}
                    onClick={() => onAcknowledge(alert.id)}
                  >
                    Ack
                  </button>
                ) : null}
              </div>
              <div style={{ fontSize: "0.8rem", color: "#0f172a" }}>{alert.message}</div>
              <div style={{ fontSize: "0.72rem", color: "#64748b" }}>
                {new Date(alert.last_triggered_at || alert.created_at).toLocaleString()}
              </div>
            </div>
          ))
        )}

        <Link
          to="/alerts"
          onClick={onClose}
          style={{
            textAlign: "center",
            fontSize: "0.82rem",
            fontWeight: 600,
            color: "#0d9488",
            padding: "6px 0",
          }}
        >
          View all alerts
        </Link>
      </div>
    </div>
  );
}
