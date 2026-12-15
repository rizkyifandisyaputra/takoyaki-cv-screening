import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { useToast } from "../context/ToastContext.jsx";

const MENU = [
  { to: "/dashboard", icon: "▦", label: "Dashboard" },
  { to: "/upload", icon: "＋", label: "Masukan PDF" },
  { to: "/riwayat", icon: "◷", label: "Riwayat" },
  { to: "/pengaturan", icon: "⚙\uFE0E", label: "Pengaturan" },
];

/** Laci menu: tertutup secara bawaan, menutup sendiri setelah memilih menu. */
export default function Sidebar({ open, onClose }) {
  const { logout } = useAuth();
  const showToast = useToast();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    onClose();
    showToast("Kamu telah keluar dari akun.");
    navigate("/login", { replace: true });
  };

  return (
    <aside className={`sidebar${open ? " open" : ""}`} id="sidebar" aria-label="Navigasi utama" aria-hidden={!open}>
      <div className="sidebar-head">
        <div className="brand-mark" aria-hidden="true">
          <span>た</span>
        </div>
        <strong>Takoyaki Nusantara</strong>
        <button type="button" className="icon-btn" aria-label="Tutup menu" onClick={onClose}>
          ×
        </button>
      </div>

      <nav className="navigation">
        {MENU.map(({ to, icon, label }) => (
          <NavLink
            key={to}
            to={to}
            onClick={onClose}
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            <span className="nav-icon">{icon}</span>
            {label}
          </NavLink>
        ))}
      </nav>

      <button type="button" className="logout-btn" onClick={handleLogout}>
        <span className="nav-icon">⇥</span> Logout
      </button>
    </aside>
  );
}
