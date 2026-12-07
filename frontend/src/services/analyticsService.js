import { apiGet, apiPost } from "./api";

export async function getAnalyticsSummary(params = {}, signal = undefined) {
  return apiGet("/api/v1/analytics/summary", params, signal);
}

export async function getFlowSeries(params = {}, signal = undefined) {
  return apiGet("/api/v1/analytics/flow-series", params, signal);
}

export async function getWaterUsage(params = {}, signal = undefined) {
  return apiGet("/api/v1/analytics/water-usage", params, signal);
}

export async function getAnomalies(params = {}, signal = undefined) {
  return apiGet("/api/v1/analytics/anomalies", params, signal);
}

export async function labelAnomalyEvent(anomalyId, payload) {
  return apiPost(`/api/v1/analytics/anomalies/${anomalyId}/label`, payload);
}
