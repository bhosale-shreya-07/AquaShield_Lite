import { useCallback, useEffect, useRef, useState } from "react";
import { loadFrontendSettings } from "../services/api";
import { acknowledgeAlert as acknowledgeAlertApi, getActiveAlerts } from "../services/alertService";
import { getFlowSeries } from "../services/analyticsService";
import {
  getDevices,
  getHealth,
  getLatestTelemetry,
  getTelemetryStatistics,
} from "../services/telemetryService";

export function useTelemetry({
  deviceId = undefined,
  intervalMs = undefined,
  includeFlowSeries = true,
  flowLimit = 40,
  enabled = true,
} = {}) {
  const [settings, setSettings] = useState(() => loadFrontendSettings());
  const [health, setHealth] = useState(null);
  const [devices, setDevices] = useState([]);
  const [latestList, setLatestList] = useState([]);
  const [statistics, setStatistics] = useState(null);
  const [flowSeries, setFlowSeries] = useState([]);
  const [flowThreshold, setFlowThreshold] = useState(5.0);
  const [activeAlerts, setActiveAlerts] = useState([]);

  const [loading, setLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [backendOnline, setBackendOnline] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  const inFlightRef = useRef(false);
  const abortRef = useRef(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    const onSettingsChange = (event) => {
      setSettings(event.detail || loadFrontendSettings());
    };
    window.addEventListener("aquashield-settings-changed", onSettingsChange);
    return () => {
      mountedRef.current = false;
      window.removeEventListener("aquashield-settings-changed", onSettingsChange);
      if (abortRef.current) {
        abortRef.current.abort();
      }
    };
  }, []);

  const fetchSnapshot = useCallback(
    async ({ manual = false } = {}) => {
      if (inFlightRef.current && !manual) {
        return;
      }
      if (manual && abortRef.current) {
        abortRef.current.abort();
      }

      const controller = new AbortController();
      abortRef.current = controller;
      inFlightRef.current = true;

      if (mountedRef.current) {
        setIsRefreshing(true);
      }

      try {
        const requests = [
          getHealth(controller.signal),
          getDevices({ page: 1, page_size: 50 }, controller.signal),
          getLatestTelemetry(deviceId, controller.signal),
          getTelemetryStatistics({ device_id: deviceId }, controller.signal),
          getActiveAlerts({ device_id: deviceId, page: 1, page_size: 25 }, controller.signal),
        ];
        if (includeFlowSeries) {
          requests.push(getFlowSeries({ device_id: deviceId, limit: flowLimit }, controller.signal));
        }

        const results = await Promise.all(requests);
        if (!mountedRef.current || controller.signal.aborted) {
          return;
        }

        const [healthData, devicesData, latestData, statsData, alertsData, seriesData] = results;

        setHealth(healthData);
        setDevices(devicesData?.items || []);
        setLatestList(latestData || []);
        setStatistics(statsData || null);
        setActiveAlerts(alertsData?.items || []);

        if (includeFlowSeries && seriesData) {
          setFlowSeries(seriesData.series || []);
          if (typeof seriesData.threshold_lpm === "number") {
            setFlowThreshold(seriesData.threshold_lpm);
          }
        }

        setBackendOnline(true);
        setError(null);
        setLastUpdated(new Date());
      } catch (err) {
        if (err?.isCanceled || !mountedRef.current) {
          return;
        }
        if (err?.isUnavailable) {
          setBackendOnline(false);
          setError("Backend server unavailable. Please check your server connection.");
        } else {
          setError(err?.message || "Failed to fetch telemetry data.");
        }
      } finally {
        inFlightRef.current = false;
        if (mountedRef.current) {
          setLoading(false);
          setIsRefreshing(false);
        }
      }
    },
    [deviceId, flowLimit, includeFlowSeries]
  );

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return;
    }
    fetchSnapshot({ manual: true });
  }, [enabled, fetchSnapshot]);

  const effectiveInterval = intervalMs ?? settings.refreshIntervalMs;

  useEffect(() => {
    if (!enabled || !settings.autoRefreshEnabled) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      fetchSnapshot({ manual: false });
    }, effectiveInterval);
    return () => {
      window.clearInterval(timer);
    };
  }, [enabled, settings.autoRefreshEnabled, effectiveInterval, fetchSnapshot]);

  const acknowledgeAlert = useCallback(
    async (alertId, payload = { acknowledged_by: "dashboard-operator" }) => {
      const updated = await acknowledgeAlertApi(alertId, payload);
      setActiveAlerts((prev) => prev.filter((item) => item.id !== alertId));
      return updated;
    },
    []
  );

  const primaryLatest = latestList.length > 0 ? latestList[0] : null;
  const primaryDevice =
    devices.find((d) => (deviceId ? d.device_id === deviceId : d.device_id === primaryLatest?.device_id)) ||
    devices[0] ||
    null;

  return {
    health,
    devices,
    primaryDevice,
    latestList,
    latestTelemetry: primaryLatest,
    statistics,
    flowSeries,
    flowThreshold,
    activeAlerts,
    loading,
    isRefreshing,
    backendOnline,
    error,
    lastUpdated,
    settings,
    refresh: () => fetchSnapshot({ manual: true }),
    acknowledgeAlert,
  };
}
