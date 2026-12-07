import { AlertTriangle, CheckCircle2, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import AlertCard from "../components/AlertCard";
import LoadingSpinner from "../components/LoadingSpinner";
import StatCard from "../components/StatCard";
import { acknowledgeAlert, getAlerts, getAlertStatistics } from "../services/alertService";

export default function Alerts({ onAlertsMutated }) {
  const [tab, setTab] = useState("all"); // all | active | acknowledged
  const [severity, setSeverity] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [page, setPage] = useState(1);

  const [alerts, setAlerts] = useState([]);
  const [pagination, setPagination] = useState({ total: 0, page: 1, page_size: 20, total_pages: 0 });
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchAlertsData = useCallback(
    async (signal) => {
      setLoading(true);
      setError(null);
      try {
        const acknowledgedParam =
          tab === "active" ? false : tab === "acknowledged" ? true : undefined;

        const [listData, statsData] = await Promise.all([
          getAlerts(
            {
              acknowledged: acknowledgedParam,
              severity: severity || undefined,
              start_date: startDate ? new Date(startDate).toISOString() : undefined,
              end_date: endDate ? new Date(`${endDate}T23:59:59`).toISOString() : undefined,
              page,
              page_size: 20,
            },
            signal
          ),
          getAlertStatistics({}, signal),
        ]);

        setAlerts(listData?.items || []);
        setPagination(listData?.pagination || { total: 0, page: 1, page_size: 20, total_pages: 0 });
        setStats(statsData || null);
      } catch (err) {
        if (!err?.isCanceled) {
          setError(err?.message || "Failed to load alerts.");
        }
      } finally {
        setLoading(false);
      }
    },
    [tab, severity, startDate, endDate, page]
  );

  useEffect(() => {
    const controller = new AbortController();
    fetchAlertsData(controller.signal);
    return () => controller.abort();
  }, [fetchAlertsData]);

  async function handleAcknowledge(alertId) {
    const updated = await acknowledgeAlert(alertId, {
      acknowledged_by: "dashboard-operator",
      note: "Acknowledged via Alert Management console",
    });
    setAlerts((prev) =>
      tab === "active"
        ? prev.filter((item) => item.id !== alertId)
        : prev.map((item) => (item.id === alertId ? updated : item))
    );
    setStats((prev) =>
      prev
        ? {
            ...prev,
            active_alerts: Math.max(0, prev.active_alerts - 1),
            acknowledged_alerts: prev.acknowledged_alerts + 1,
          }
        : prev
    );
    if (onAlertsMutated) {
      onAlertsMutated();
    }
  }

  const filteredAlerts = alerts.filter((alert) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      alert.alert_type.toLowerCase().includes(q) ||
      alert.message.toLowerCase().includes(q) ||
      alert.device_id.toLowerCase().includes(q) ||
      alert.severity.toLowerCase().includes(q)
    );
  });

  return (
    <>
      {stats ? (
        <div className="stats-grid">
          <StatCard
            label="Total Recorded Alerts"
            value={String(stats.total_alerts)}
            meta="All alert types and severities"
            icon={AlertTriangle}
            variant="navy"
          />
          <StatCard
            label="Active Unacknowledged"
            value={String(stats.active_alerts)}
            meta={`Critical: ${stats.by_severity?.critical || 0} | Warning: ${stats.by_severity?.warning || 0}`}
            icon={AlertTriangle}
            variant={stats.active_alerts > 0 ? "critical" : "teal"}
          />
          <StatCard
            label="Acknowledged Alerts"
            value={String(stats.acknowledged_alerts)}
            meta="Reviewed and cleared by operator"
            icon={CheckCircle2}
            variant="teal"
          />
        </div>
      ) : null}

      <div className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div className="tab-group" role="tablist" aria-label="Alert status filter">
            {[
              { id: "all", label: "All Alerts" },
              { id: "active", label: "Active" },
              { id: "acknowledged", label: "Acknowledged" },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={tab === item.id}
                className={`tab-btn ${tab === item.id ? "active" : ""}`}
                onClick={() => {
                  setTab(item.id);
                  setPage(1);
                }}
              >
                {item.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            className="icon-button"
            onClick={() => {
              setSeverity("");
              setSearchQuery("");
              setStartDate("");
              setEndDate("");
              setPage(1);
            }}
          >
            Reset Filters
          </button>
        </div>

        <div className="filter-bar" style={{ marginBottom: 16 }}>
          <div className="form-field grow">
            <label htmlFor="alert-search">Search Alerts</label>
            <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
              <Search size={15} color="#64748b" style={{ position: "absolute", left: 10 }} />
              <input
                id="alert-search"
                type="text"
                className="input"
                style={{ width: "100%", paddingLeft: 32 }}
                placeholder="Search by type, message, or device ID..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
          </div>

          <div className="form-field">
            <label htmlFor="alert-severity">Severity</label>
            <select
              id="alert-severity"
              className="select"
              value={severity}
              onChange={(e) => {
                setSeverity(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Severities</option>
              <option value="critical">Critical</option>
              <option value="warning">Warning</option>
              <option value="info">Info</option>
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="alert-start-date">From Date</label>
            <input
              id="alert-start-date"
              type="date"
              className="input"
              value={startDate}
              onChange={(e) => {
                setStartDate(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <div className="form-field">
            <label htmlFor="alert-end-date">To Date</label>
            <input
              id="alert-end-date"
              type="date"
              className="input"
              value={endDate}
              onChange={(e) => {
                setEndDate(e.target.value);
                setPage(1);
              }}
            />
          </div>
        </div>

        {error ? (
          <div className="banner error" style={{ marginBottom: 12 }}>
            <span>{error}</span>
          </div>
        ) : null}

        {loading ? (
          <LoadingSpinner label="Loading alerts..." />
        ) : filteredAlerts.length === 0 ? (
          <div className="empty-state">
            <CheckCircle2 size={26} color="#059669" />
            <div>No alerts match the selected filters.</div>
          </div>
        ) : (
          <div className="alert-list">
            {filteredAlerts.map((alert) => (
              <AlertCard key={alert.id} alert={alert} onAcknowledge={handleAcknowledge} />
            ))}
          </div>
        )}

        {pagination.total_pages > 1 ? (
          <div className="pagination-bar">
            <span>
              Page {pagination.page} of {pagination.total_pages} ({pagination.total} alerts)
            </span>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                type="button"
                className="icon-button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </button>
              <button
                type="button"
                className="icon-button"
                disabled={page >= pagination.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </button>
            </div>
          </div>
        ) : null}
      </div>
    </>
  );
}
