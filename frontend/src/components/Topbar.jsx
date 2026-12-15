import { useAuth } from "../context/AuthContext.jsx";

export default function Topbar({ onMenu }) {
  const { user } = useAuth();

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button type="button" className="menu-btn" aria-label="Buka menu" aria-controls="sidebar" onClick={onMenu}>
          ☰
        </button>
        <strong className="topbar-title">Takoyaki Nusantara</strong>
      </div>
      <div className="topbar-right">
        <span className="account">
          <small>Akun</small>
          <strong>{user?.name}</strong>
        </span>
        <span className="status-pill">
          <span className="status-dot"></span>Aktif
        </span>
      </div>
    </header>
  );
}
