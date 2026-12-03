// All network access goes through here. The browser never talks to MySQL.
const BASE = import.meta.env.VITE_API_BASE || ""; // empty = same origin (Vite proxy)
let csrfToken = null;

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data || {};
    this.fields = (data && data.fields) || {};
  }
}

async function ensureCsrf() {
  if (!csrfToken) {
    const r = await fetch(`${BASE}/api/auth/csrf`, { credentials: "include" });
    csrfToken = (await r.json()).csrf_token;
  }
  return csrfToken;
}

async function request(path, { method = "GET", body, query } = {}) {
  const url = new URL(`${BASE}${path}`, window.location.origin);
  if (query) Object.entries(query).forEach(([k, v]) => v != null && v !== "" && url.searchParams.set(k, v));
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = await ensureCsrf();

  let res;
  try {
    res = await fetch(url, { method, headers, credentials: "include", body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError("Cannot reach the server. Is the Flask backend running?", 0);
  }
  let data = null;
  try { data = await res.json(); } catch { /* non-JSON error page */ }
  if (data && data.csrf_token) csrfToken = data.csrf_token;
  if (!res.ok) throw new ApiError((data && (data.message || data.error)) || `Request failed (${res.status})`, res.status, data);
  return data;
}

export const api = {
  me: () => request("/api/auth/me"),
  register: (b) => request("/api/auth/register", { method: "POST", body: b }),
  login: (b) => request("/api/auth/login", { method: "POST", body: b }),
  logout: () => request("/api/auth/logout", { method: "POST", body: {} }),
  getProfile: () => request("/api/profile"),
  updateProfile: (b) => request("/api/profile", { method: "PUT", body: b }),
  dishes: (diet) => request("/api/dishes/filtered", { query: { diet } }),
  recommended: () => request("/api/dishes/recommended"),
  dish: (id) => request(`/api/dishes/${encodeURIComponent(id)}`),
};

// Interface option lists defined in the project's database documentation.
export const DIET_OPTIONS = ["Any", "Vegetarian", "Vegan", "Eggetarian", "Non-vegetarian"];
export const ALLERGEN_OPTIONS = ["None", "Milk", "Fish", "Legume", "Wheat / gluten"];
export const MISSING = "Information not available in the database.";
