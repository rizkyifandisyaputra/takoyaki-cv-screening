export const BASE_URL = import.meta.env.VITE_API_URL || "/api";
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";

const TOKEN_KEY = "token";
const USER_KEY = "user";

export const session = {
  getToken: () => localStorage.getItem(TOKEN_KEY),
  getUser: () => {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY));
    } catch {
      return null;
    }
  },
  save: (token, user) => {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
};

async function send(path, { method = "GET", body, isForm = false } = {}) {
  const headers = {};
  const token = session.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !isForm) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    });
  } catch {
    throw new Error("Tidak bisa terhubung ke server. Pastikan backend sudah berjalan.");
  }

  if (res.status === 401) {
    session.clear();
    window.dispatchEvent(new Event("auth:expired"));
  }

  if (!res.ok) {
    const err = await res.json().catch(() => null);
    // Proxy Vite membalas 5xx tanpa isi kalau backend mati
    if (!err && res.status >= 500) throw new Error("Server tidak merespons. Pastikan backend sudah berjalan.");
    const detail = typeof err?.detail === "string" ? err.detail : "";
    throw new Error(err?.message || detail || `Permintaan gagal (${res.status})`);
  }

  return res;
}

export async function request(path, options) {
  const res = await send(path, options);
  return res.status === 204 ? null : res.json();
}

export async function requestBlob(path) {
  const res = await send(path);
  return res.blob();
}
