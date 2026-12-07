import {
  Activity,
  AlertTriangle,
  BarChart3,
  Cpu,
  Droplets,
  LayoutDashboard,
  LogOut,
  Settings,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import logoSvg from "../assets/logo.svg";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/live", label: "Live Monitoring", icon: Activity },
  { to: "/alerts", label: "Alerts", icon: AlertTriangle, showBadge: true },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/water-usage", label: "Water Usage", icon: Droplets },
  { to: "/devices", label: "Device Status", icon: Cpu },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function Sidebar({
  isOpen,
  onClose,
  activeAlertsCount = 0,
  backendOnline = true,
  user = null,
  onLogout,
}) {
  return (
    <>
      <div
        className={`sidebar-backdrop ${isOpen ? "open" : ""}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${isOpen ? "open" : ""}`} aria-label="Main navigation">
        <div className="sidebar-brand">
          <img src={logoSvg} alt="AquaShield Lite logo" />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="sidebar-brand-title">AquaShield Lite</div>
            <div className="sidebar-brand-sub">IoT Water Intelligence</div>
          </div>
          <button
            type="button"
            className="menu-toggle-btn"
            onClick={onClose}
            aria-label="Close navigation menu"
            style={{ background: "transparent", borderColor: "rgba(255,255,255,0.2)", color: "#fff" }}
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-section-label">Monitoring</div>
          {NAV_ITEMS.slice(0, 3).map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={onClose}
                className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
              >
                <span className="sidebar-link-inner">
                  <Icon size={18} />
                  <span>{item.label}</span>
                </span>
                {item.showBadge && activeAlertsCount > 0 ? (
                  <span className="sidebar-badge">{activeAlertsCount}</span>
                ) : null}
              </NavLink>
            );
          })}

          <div className="sidebar-section-label">Intelligence & Hardware</div>
          {NAV_ITEMS.slice(3, 6).map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onClose}
                className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
              >
                <span className="sidebar-link-inner">
                  <Icon size={18} />
                  <span>{item.label}</span>
                </span>
              </NavLink>
            );
          })}

          <div className="sidebar-section-label">System</div>
          {NAV_ITEMS.slice(6).map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onClose}
                className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
              >
                <span className="sidebar-link-inner">
                  <Icon size={18} />
                  <span>{item.label}</span>
                </span>
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div>ESP32 + YF-S201 Platform</div>
          <div style={{ marginTop: 4, color: backendOnline ? "#5eead4" : "#fca5a5" }}>
            API: {backendOnline ? "Connected" : "Disconnected"}
          </div>
          {user ? (
            <div
              style={{
                marginTop: 10,
                paddingTop: 10,
                borderTop: "1px solid rgba(255,255,255,0.08)",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 8,
              }}
            >
              <div style={{ minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {user.email}
              </div>
              <button
                type="button"
                onClick={onLogout}
                title="Log out"
                aria-label="Log out from sidebar"
                style={{
                  border: "none",
                  background: "rgba(255,255,255,0.1)",
                  color: "#ffffff",
                  borderRadius: 6,
                  padding: "4px 8px",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 4,
                  fontSize: "0.72rem",
                }}
              >
                <LogOut size={12} />
                <span>Exit</span>
              </button>
            </div>
          ) : null}
        </div>
      </aside>
    </>
  );
}
