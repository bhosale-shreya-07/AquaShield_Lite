import { apiGet, apiPost } from "./api";

export async function getAlerts(params = {}, signal = undefined) {
  return apiGet("/api/v1/alerts", params, signal);
}

export async function getActiveAlerts(params = {}, signal = undefined) {
  return apiGet("/api/v1/alerts/active", params, signal);
}

export async function acknowledgeAlert(alertId, payload = { acknowledged_by: "operator" }) {
  return apiPost(`/api/v1/alerts/${alertId}/acknowledge`, payload);
}

export async function getAlertStatistics(params = {}, signal = undefined) {
  return apiGet("/api/v1/alerts/statistics", params, signal);
}
