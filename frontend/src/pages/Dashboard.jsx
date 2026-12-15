import { Link } from "react-router-dom";
import ApiStatus from "../components/ApiStatus.jsx";
import ResultItem from "../components/ResultItem.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useResults } from "../context/ResultsContext.jsx";
import { byScoreDesc } from "../utils/format.js";

const today = () =>
  new Intl.DateTimeFormat("id-ID", { day: "numeric", month: "long", year: "numeric" }).format(new Date());

export default function Dashboard() {
  const { user } = useAuth();
  const { records } = useResults();
  const count = (label) => records.filter((r) => r.label === label).length;

  const total = records.length;
  const selected = count("cocok"); 
  const review = count("cukup"); 
  const top = records.filter((r) => r.score != null).sort(byScoreDesc).slice(0, 5);

  const spread = [
    ["cocok", selected],
    ["cukup", review],
    ["kurang", count("kurang")],
    ["error", count("ERROR")],
  ];

  return (
    <>
      <section className="welcome">
        <div>
          <h1>Selamat datang, {user?.name}!</h1>
          <p>Kelola proses seleksi CV dengan lebih mudah dan cepat.</p>
        </div>
        <div className="date-chip" id="todayDate">{today()}</div>
      </section>

      <section className="stats-grid">
        <article className="stat-card">
          <div className="stat-icon green-icon">▤</div>
          <div>
            <p>Total CV Masuk</p>
            <strong id="totalCv">{total}</strong>
            <small>Dokumen tersimpan</small>
          </div>
        </article>
        <article className="stat-card">
          <div className="stat-icon red-icon">◎</div>
          <div>
            <p>Dalam Proses</p>
            <strong id="inProcess">{review}</strong>
            <small>Menunggu peninjauan</small>
          </div>
        </article>
        <article className="stat-card">
          <div className="stat-icon gold-icon">✓</div>
          <div>
            <p>Kandidat Terpilih</p>
            <strong id="selectedCv">{selected}</strong>
            <small>Lolos penyaringan</small>
          </div>
        </article>
      </section>

      <section className="dashboard-columns">
        <div className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">KANDIDAT</p>
              <h3>Peringkat Teratas</h3>
            </div>
            <Link className="text-link" to="/riwayat">Lihat semua →</Link>
          </div>

          {top.length ? (
            <div className="history-list">
              {top.map((r, i) => (
                <ResultItem key={r.id} record={r} rank={i + 1} compact />
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <span>▤</span>
              <strong>Belum ada aktivitas</strong>
              <p>CV yang kamu unggah akan muncul di sini.</p>
              <Link className="text-link" to="/upload">Unggah CV pertama →</Link>
            </div>
          )}
        </div>

        <div className="stack">
          <ApiStatus />

          <div className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">RINGKASAN</p>
                <h3>Sebaran Hasil</h3>
              </div>
            </div>
            <div className="prob-list spread">
              {spread.map(([label, n]) => (
                <div className="prob-row" key={label}>
                  <span>{label === "error" ? "gagal" : label}</span>
                  <div className="prob-bar">
                    <i className={label} style={{ width: total ? `${(n / total) * 100}%` : "0%" }}></i>
                  </div>
                  <span>{n}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <footer className="footer">
        © 2026 <strong>Takoyaki Nusantara</strong> · CV Screening System
      </footer>
    </>
  );
}
