import { request, USE_MOCK } from "./api.js";

const USERS_KEY = "mock_users";

const readUsers = () => {
  try {
    return JSON.parse(localStorage.getItem(USERS_KEY)) || [];
  } catch {
    return [];
  }
};

async function hashPassword(password, salt) {
  if (!window.crypto?.subtle) {
    throw new Error("Mode demo butuh localhost atau HTTPS.");
  }
  const data = new TextEncoder().encode(`${salt}:${password}`);
  const digest = await window.crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export async function register(name, email, password) {
  if (!USE_MOCK) {
    const { user } = await request("/auth/register", { method: "POST", body: { name, email, password } });
    return user;
  }

  const users = readUsers();
  if (users.some((u) => u.email === email)) throw new Error("Email sudah terdaftar.");

  const salt = window.crypto.randomUUID();
  const hash = await hashPassword(password, salt);
  users.push({ name, email, salt, hash });
  localStorage.setItem(USERS_KEY, JSON.stringify(users));
  return { name, email };
}

export async function login(email, password) {
  if (!USE_MOCK) {
    return request("/auth/login", { method: "POST", body: { email, password } });
  }

  const user = readUsers().find((u) => u.email === email);
  if (!user || (await hashPassword(password, user.salt)) !== user.hash) {
    throw new Error("Email atau kata sandi salah.");
  }
  return { token: "demo-token", user: { name: user.name, email: user.email } };
}
