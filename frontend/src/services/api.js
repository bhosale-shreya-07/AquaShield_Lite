import axios from "axios";

const SETTINGS_STORAGE_KEY = "aquashield_lite_settings";
const AUTH_TOKEN_KEY = "aquashield_auth_token";
const AUTH_USER_KEY = "aquashield_auth_user";

export function getStoredToken() {
  try {
    return window.localStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function getStoredUser() {
  try {
    const raw = window.localStorage.getItem(AUTH_USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setAuthSession(token, user) {
  window.localStorage.setItem(AUTH_TOKEN_KEY, token);
  window.localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
  window.dispatchEvent(new CustomEvent("aquashield-auth-changed", { detail: { user, token } }));
}

export function clearAuthSession({ expired = false } = {}) {
  window.localStorage.removeItem(AUTH_TOKEN_KEY);
  window.localStorage.removeItem(AUTH_USER_KEY);
  window.dispatchEvent(
    new CustomEvent("aquashield-auth-changed", { detail: { user: null, token: null, expired } })
  );
}

export const DEFAULT_FRONTEND_SETTINGS = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000",
  refreshIntervalMs: 4000,
  theme: "light",
  showInfoAlerts: true,
  highlightCriticalBanner: true,
  autoRefreshEnabled: true,
};

export function loadFrontendSettings() {
  try {
    const raw = window.localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (!raw) {
      return { ...DEFAULT_FRONTEND_SETTINGS };
    }
    const parsed = JSON.parse(raw);
    return {
      ...DEFAULT_FRONTEND_SETTINGS,
      ...parsed,
      apiBaseUrl: (parsed.apiBaseUrl || DEFAULT_FRONTEND_SETTINGS.apiBaseUrl).replace(/\/+$/, ""),
      refreshIntervalMs: Math.max(2000, Number(parsed.refreshIntervalMs) || 4000),
    };
  } catch {
    return { ...DEFAULT_FRONTEND_SETTINGS };
  }
}

export function saveFrontendSettings(nextSettings) {
  const sanitized = {
    ...DEFAULT_FRONTEND_SETTINGS,
    ...nextSettings,
    apiBaseUrl: (nextSettings.apiBaseUrl || DEFAULT_FRONTEND_SETTINGS.apiBaseUrl).replace(/\/+$/, ""),
    refreshIntervalMs: Math.max(2000, Number(nextSettings.refreshIntervalMs) || 4000),
  };
  window.localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(sanitized));
  window.dispatchEvent(new CustomEvent("aquashield-settings-changed", { detail: sanitized }));
  return sanitized;
}

export function resetFrontendSettings() {
  window.localStorage.removeItem(SETTINGS_STORAGE_KEY);
  const defaults = { ...DEFAULT_FRONTEND_SETTINGS };
  window.dispatchEvent(new CustomEvent("aquashield-settings-changed", { detail: defaults }));
  return defaults;
}

export function getApiBaseUrl() {
  return loadFrontendSettings().apiBaseUrl;
}

const apiClient = axios.create({
  timeout: 8000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  config.baseURL = getApiBaseUrl();
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const reqUrl = error?.config?.url || "";
    const isAuthEndpoint = reqUrl.includes("/api/v1/auth/login") || reqUrl.includes("/api/v1/auth/register");
    if (status === 401 && !isAuthEndpoint && getStoredToken()) {
      clearAuthSession({ expired: true });
    }
    return Promise.reject(error);
  }
);

export class ApiError extends Error {
  constructor(message, { status = 0, isUnavailable = false, isCanceled = false, errors = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.isUnavailable = isUnavailable;
    this.isCanceled = isCanceled;
    this.errors = errors;
  }
}

export function unwrapEnvelope(response) {
  const payload = response?.data;
  if (!payload || typeof payload !== "object" || typeof payload.success !== "boolean") {
    throw new ApiError("Invalid response format received from backend server.", {
      status: response?.status || 500,
    });
  }
  if (!payload.success) {
    throw new ApiError(payload.message || "Backend request returned an error.", {
      status: response?.status || 400,
      errors: payload.errors || null,
    });
  }
  return payload.data;
}

export function normalizeApiError(error) {
  if (error instanceof ApiError) {
    return error;
  }
  if (axios.isCancel(error) || error?.code === "ERR_CANCELED" || error?.name === "CanceledError") {
    return new ApiError("Request canceled", { isCanceled: true });
  }
  if (error?.code === "ECONNABORTED") {
    return new ApiError("Backend server request timed out. Please check your server connection.", {
      isUnavailable: true,
    });
  }
  if (!error?.response) {
    return new ApiError("Backend server unavailable. Please check your server connection.", {
      isUnavailable: true,
    });
  }
  const status = error.response.status;
  const serverMsg = error.response.data?.message || error.response.data?.detail || error.message;
  return new ApiError(serverMsg || `Request failed with status ${status}`, {
    status,
    isUnavailable: status >= 502,
    errors: error.response.data?.errors || null,
  });
}

export async function apiGet(path, params = {}, signal = undefined) {
  try {
    const cleanParams = Object.fromEntries(
      Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== "")
    );
    const response = await apiClient.get(path, { params: cleanParams, signal });
    return unwrapEnvelope(response);
  } catch (error) {
    throw normalizeApiError(error);
  }
}

export async function apiPost(path, body = undefined, signal = undefined) {
  try {
    const response = await apiClient.post(path, body, { signal });
    return unwrapEnvelope(response);
  } catch (error) {
    throw normalizeApiError(error);
  }
}

export default apiClient;
