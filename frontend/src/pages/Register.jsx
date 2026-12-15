import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { useToast } from "../context/ToastContext.jsx";

export default function Register() {
  const { register, isLoggedIn } = useAuth();
  const showToast = useToast();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  if (isLoggedIn) return <Navigate to="/dashboard" replace />;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    if (password !== confirm) return setError("Kata sandi dan pengulangannya tidak sama.");

    setLoading(true);
    try {
      const user = await register(name, email, password);
      showToast("Akun berhasil dibuat. Silakan masuk.");
      navigate("/login", { replace: true, state: { email: user.email } });
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop show auth-page" id="registerModal">
      <section className="login-modal" role="dialog" aria-modal="true" aria-labelledby="registerTitle">
        <p className="auth-brand">Takoyaki Nusantara</p>
        <h2 id="registerTitle">Buat akun</h2>
        <p className="login-desc">Daftar dulu, lalu masuk dengan akun yang kamu buat.</p>

        <form id="registerForm" onSubmit={handleSubmit}>
          <label htmlFor="name">Nama lengkap</label>
          <input
            id="name"
            type="text"
            placeholder="Masukkan nama lengkap"
            autoComplete="name"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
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
            placeholder="Minimal 8 karakter"
            autoComplete="new-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <label htmlFor="confirm">Ulangi kata sandi</label>
          <input
            id="confirm"
            type="password"
            placeholder="Ketik ulang kata sandi"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
          {error && <p className="form-error">{error}</p>}
          <button className="black-btn" type="submit" disabled={loading}>
            Daftar <span>→</span>
          </button>
        </form>

        <small className="auth-switch">
          Sudah punya akun? <Link to="/login">Masuk</Link>
        </small>
      </section>
    </div>
  );
}
