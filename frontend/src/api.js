import axios from "axios";

const REFRESH_KEY = "refresh_token";

// The access token lives in memory only; the refresh token survives reloads.
let accessToken = null;
let authFailureHandler = null;

export const tokens = {
  getAccess: () => accessToken,
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  set({ access, refresh }) {
    if (access) accessToken = access;
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    accessToken = null;
    localStorage.removeItem(REFRESH_KEY);
  },
};

/** Called when the session cannot be restored (refresh failed). */
export function setAuthFailureHandler(handler) {
  authFailureHandler = handler;
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
});

api.interceptors.request.use((config) => {
  // `skipAuth` is used for public endpoints: DRF answers 401 to a stale
  // token even when the endpoint itself is public.
  if (accessToken && !config.skipAuth) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

// One refresh at a time: parallel 401s share the same request.
let refreshPromise = null;

function refreshAccess() {
  const refresh = tokens.getRefresh();
  if (!refresh) {
    return Promise.reject(new Error("No refresh token"));
  }
  if (!refreshPromise) {
    refreshPromise = api
      .post("/auth/refresh/", { refresh }, { skipAuth: true })
      .then(({ data }) => {
        tokens.set(data);
        return data.access;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const status = error.response?.status;

    if (status !== 401 || !original || original._retry || original.skipAuth) {
      throw error;
    }

    original._retry = true;
    try {
      await refreshAccess();
    } catch {
      tokens.clear();
      if (authFailureHandler) authFailureHandler();
      throw error;
    }
    return api(original);
  },
);

/** Turn an axios/DRF error into a user-friendly string. */
export function getErrorMessage(error) {
  if (!error) return "";
  if (!error.response) {
    return "Cannot reach the server. Please try again later.";
  }

  const data = error.response.data;
  if (typeof data === "string" && data && !data.startsWith("<")) return data;

  if (data && typeof data === "object") {
    if (typeof data.detail === "string") return data.detail;
    if (typeof data.message === "string") return data.message;

    const parts = Object.entries(data).map(([field, value]) => {
      const text = Array.isArray(value) ? value.join(" ") : String(value);
      return field === "non_field_errors" ? text : `${field}: ${text}`;
    });
    if (parts.length) return parts.join(" ");
  }

  return `Request failed (HTTP ${error.response.status}).`;
}

export default api;
