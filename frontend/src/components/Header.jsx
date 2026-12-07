import { Bell, LogOut, Menu, RefreshCw, Server, User } from "lucide-react";
import { useEffect, useState } from "react";
import NotificationPanel from "./NotificationPanel";
import StatusIndicator from "./StatusIndicator";

export default function Header({
  title,
  subtitle,
  onMenuToggle,
  backendOnline,
  systemOnline,
  activeAlerts = [],
  onRefresh,
  isRefreshing = false,
  onAcknowledgeAlert,
  user,
  onLogout,
}) {
  const [now, setNow] = useState(() => new Date());
  const [notifOpen, setNotifOpen] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const formattedClock = now.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });

  return (
    <header className="top-header">
      <div className="header-left">
        <button
          type="button"
          className="menu-toggle-btn"
          onClick={onMenuToggle}
          aria-label="Open navigation menu"
        >
          <Menu size={20} />
        </button>
        <div className="header-title-group">
          <h1>{title}</h1>
          {subtitle ? <div className="header-subtitle">{subtitle}</div> : null}
        </div>
      </div>

      <div className="header-right">
        <StatusIndicator
          status={systemOnline ? "online" : "offline"}
          label={systemOnline ? "System Online" : "System Offline"}
        />

        <span className="status-pill info" title="FastAPI Backend Status">
          <Server size={13} />
          <span>{backendOnline ? "Backend Connected" : "Backend Unavailable"}</span>
        </span>

        <div className="header-clock tabular-nums" aria-label="Current date and time">
          {formattedClock}
        </div>

        <div className="notification-wrapper">
          <button
            type="button"
            className="icon-button"
            onClick={() => setNotifOpen((prev) => !prev)}
            aria-label="Toggle active notifications"
            aria-expanded={notifOpen}
          >
            <Bell size={16} />
            {activeAlerts.length > 0 ? (
              <span className="notif-count-dot">{activeAlerts.length}</span>
            ) : null}
          </button>

          {notifOpen ? (
            <NotificationPanel
              alerts={activeAlerts}
              onClose={() => setNotifOpen(false)}
              onAcknowledge={onAcknowledgeAlert}
            />
          ) : null}
        </div>

        <button
          type="button"
          className="icon-button primary"
          onClick={onRefresh}
          disabled={isRefreshing}
          aria-label="Refresh dashboard data"
        >
          <RefreshCw size={15} className={isRefreshing ? "spin-icon" : ""} />
          <span>Refresh</span>
        </button>

        {user ? (
          <>
            <span className="user-chip" title={user.email}>
              <User size={14} />
              <span>{user.full_name}</span>
            </span>
            <button
              type="button"
              className="icon-button"
              onClick={onLogout}
              aria-label="Log out"
              title="Log out"
            >
              <LogOut size={15} />
              <span>Log Out</span>
            </button>
          </>
        ) : null}
      </div>
    </header>
  );
}
