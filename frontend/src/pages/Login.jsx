import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { useToast } from "../context/ToastContext.jsx";

export default function Login() {
  const { login, isLoggedIn } = useAuth();
  const showToast = useToast();
  const location = useLocation();
  
  const [email, setEmail] = useState(location.state?.email || "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  if (isLoggedIn) return <Navigate to={location.state?.from?.pathname || "/dashboard"} replace />;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const user = await login(email, password);
      showToast(`Berhasil masuk. Halo, ${user.name}!`);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop show auth-page" id="loginModal">
      <section className="login-modal" role="dialog" aria-modal="true" aria-labelledby="loginTitle">
        <p className="auth-brand">Takoyaki Nusantara</p>
        <h2 id="loginTitle">Selamat datang!</h2>
        <p className="login-desc">Masuk ke dashboard untuk mengelola seleksi CV.</p>

        <form id="loginForm" onSubmit={handleSubmit}>
          <label htmlFor="email">Email</label>
          <input
            id="email"
            type="email"
            placeholder="Masukkan email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <label htmlFor="password">Kata sandi</label>
          <input
            id="password"
            type="password"
            placeholder="Masukkan kata sandi"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {error && <p className="form-error">{error}</p>}
          <button className="black-btn" type="submit" disabled={loading}>
            Login <span>→</span>
          </button>
        </form>

        <small className="auth-switch">
          Belum punya akun? <Link to="/daftar">Daftar</Link>
        </small>
      </section>
    </div>
  );
}
