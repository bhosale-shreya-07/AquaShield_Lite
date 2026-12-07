import { apiGet } from "./api";

export async function getHealth(signal) {
  return apiGet("/health", {}, signal);
}

export async function getLatestTelemetry(deviceId = undefined, signal = undefined) {
  try {
    const data = await apiGet("/api/v1/telemetry/latest", { device_id: deviceId }, signal);
    if (Array.isArray(data)) {
      return data;
    }
    return data ? [data] : [];
  } catch (error) {
    if (error.status === 404) {
      return [];
    }
    throw error;
  }
}

export async function getTelemetryHistory(params = {}, signal = undefined) {
  return apiGet("/api/v1/telemetry/history", params, signal);
}

export async function getTelemetryStatistics(params = {}, signal = undefined) {
  return apiGet("/api/v1/telemetry/statistics", params, signal);
}

export async function getDevices(params = {}, signal = undefined) {
  return apiGet("/api/v1/devices", params, signal);
}

export async function getDeviceById(deviceId, signal = undefined) {
  return apiGet(`/api/v1/devices/${encodeURIComponent(deviceId)}`, {}, signal);
}
