import { apiGet, apiPost, clearAuthSession, setAuthSession } from "./api";

export async function registerUser({ fullName, email, password }) {
  const data = await apiPost("/api/v1/auth/register", {
    full_name: fullName,
    email,
    password,
  });
  setAuthSession(data.access_token, data.user);
  return data;
}

export async function loginUser({ email, password }) {
  const data = await apiPost("/api/v1/auth/login", {
    email,
    password,
  });
  setAuthSession(data.access_token, data.user);
  return data;
}

export async function fetchCurrentUser(signal = undefined) {
  return apiGet("/api/v1/auth/me", {}, signal);
}

export async function logoutUser() {
  try {
    await apiPost("/api/v1/auth/logout");
  } catch {
    // Clear local session regardless of server reachability
  } finally {
    clearAuthSession();
  }
}
