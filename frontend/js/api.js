/**
 * Reusable Fetch API client for FlowSenseAI FastAPI backend.
 */

const DEFAULT_BASE =
  window.FLOWSENSE_API_BASE ||
  (window.location.protocol.startsWith("http") && !["5500", "3000", "5173"].includes(window.location.port)
    ? ""
    : "http://127.0.0.1:8000");

const TOKEN_KEY = "flowsense_access_token";
const REFRESH_KEY = "flowsense_refresh_token";
const USER_KEY = "flowsense_user";

export const api = {
  baseUrl: DEFAULT_BASE,

  getToken() {
    return localStorage.getItem(TOKEN_KEY);
  },

  getRefreshToken() {
    return localStorage.getItem(REFRESH_KEY);
  },

  getStoredUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  },

  setSession(tokenPayload) {
    localStorage.setItem(TOKEN_KEY, tokenPayload.access_token);
    if (tokenPayload.refresh_token) {
      localStorage.setItem(REFRESH_KEY, tokenPayload.refresh_token);
    }
    if (tokenPayload.user) {
      localStorage.setItem(USER_KEY, JSON.stringify(tokenPayload.user));
    }
  },

  clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem(USER_KEY);
  },

  async tryRefresh() {
    const refreshToken = this.getRefreshToken();
    if (!refreshToken) return false;
    try {
      const res = await fetch(`${this.baseUrl}/api/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) {
        this.clearSession();
        return false;
      }
      const data = await res.json();
      this.setSession(data);
      return true;
    } catch {
      return false;
    }
  },

  async request(path, options = {}, retryOn401 = true) {
    const headers = { ...(options.headers || {}) };
    if (options.body && !(options.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    const token = this.getToken();
    if (token && !headers.Authorization) {
      headers.Authorization = `Bearer ${token}`;
    }

    const res = await fetch(`${this.baseUrl}${path}`, {
      ...options,
      headers,
    });

    if (res.status === 401 && retryOn401 && this.getRefreshToken()) {
      const refreshed = await this.tryRefresh();
      if (refreshed) {
        return this.request(path, options, false);
      }
    }

    if (!res.ok) {
      let message = `Request failed (${res.status})`;
      try {
        const errBody = await res.json();
        if (errBody.errors && Array.isArray(errBody.errors) && errBody.errors.length > 0) {
          message = errBody.errors.map((e) => `${e.field}: ${e.message}`).join("; ");
        } else if (errBody.detail) {
          message = errBody.detail;
        }
      } catch {
        // Keep generic HTTP error message
      }
      const error = new Error(message);
      error.status = res.status;
      throw error;
    }

    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      return res.json();
    }
    return res.text();
  },

  get(path) {
    return this.request(path, { method: "GET" });
  },

  post(path, body) {
    return this.request(path, {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    });
  },

  put(path, body) {
    return this.request(path, {
      method: "PUT",
      body: JSON.stringify(body ?? {}),
    });
  },

  delete(path) {
    return this.request(path, { method: "DELETE" });
  },

  async downloadFile(path, filename) {
    const token = this.getToken();
    const res = await fetch(`${this.baseUrl}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error(`Export failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
};
