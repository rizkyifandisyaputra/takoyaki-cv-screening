import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { session } from "../services/api.js";
import * as authService from "../services/authService.js";

const AuthContext = createContext(null);

const normalizeEmail = (email) => email.trim().toLowerCase();

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => (session.getToken() ? session.getUser() : null));

  const login = useCallback(async (email, password) => {
    const clean = normalizeEmail(email);
    if (!clean) throw new Error("Email wajib diisi.");
    const { token, user } = await authService.login(clean, password);
    session.save(token, user);
    setUser(user);
    return user;
  }, []);

  const register = useCallback(async (name, email, password) => {
    const cleanName = name.trim();
    const cleanEmail = normalizeEmail(email);
    if (!cleanName) throw new Error("Nama lengkap wajib diisi.");
    if (!/^\S+@\S+\.\S+$/.test(cleanEmail)) throw new Error("Format email tidak valid.");
    if (password.length < 8) throw new Error("Kata sandi minimal 8 karakter.");
    return authService.register(cleanName, cleanEmail, password);
  }, []);

  const logout = useCallback(() => {
    session.clear();
    setUser(null);
  }, []);

  useEffect(() => {
    window.addEventListener("auth:expired", logout);
    return () => window.removeEventListener("auth:expired", logout);
  }, [logout]);

  return (
    <AuthContext.Provider value={{ user, isLoggedIn: !!user, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
