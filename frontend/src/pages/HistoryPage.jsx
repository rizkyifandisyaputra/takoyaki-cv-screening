import { useMemo, useState } from "react";
import ResultItem from "../components/ResultItem.jsx";
import { useResults } from "../context/ResultsContext.jsx";
import { downloadCsv } from "../utils/csv.js";
import { byScoreDesc } from "../utils/format.js";

export default function HistoryPage() {
  const { records, loading, remove, clear } = useResults();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("semua");
  const [sort, setSort] = useState("skor");

  const list = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = records.filter(
      (r) =>
        (filter === "semua" || r.label === filter) &&
        (!q || [r.nama, r.file, r.email].some((v) => (v || "").toLowerCase().includes(q)))
    );
    
    return sort === "skor" ? [...filtered].sort(byScoreDesc) : filtered;
  }, [records, query, filter, sort]);

  const handleClear = () => {
    if (window.confirm("Hapus semua riwayat seleksi di akun ini?")) clear();
  };

  return (
    <>
      <section className="inner-page">
        <h2>Riwayat Seleksi</h2>
        <p>Total {records.length} dokumen tersimpan di akunmu.</p>

        {records.length > 0 && (
          <div className="toolbar">
            <input
              type="search"
              placeholder="Cari nama, email, atau nama file"
              aria-label="Cari"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <select aria-label="Filter label" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="semua">Semua label</option>
              <option value="cocok">Cocok</option>
              <option value="cukup">Cukup</option>
              <option value="kurang">Kurang</option>
              <option value="ERROR">Gagal</option>
            </select>
            <select aria-label="Urutkan" value={sort} onChange={(e) => setSort(e.target.value)}>
              <option value="skor">Skor tertinggi</option>
              <option value="terbaru">Terbaru</option>
            </select>
            <button type="button" className="ghost-btn" onClick={() => downloadCsv(list)}>
              Unduh CSV
            </button>
            <button type="button" className="ghost-btn danger" onClick={handleClear}>
              Hapus semua
            </button>
          </div>
        )}

        {loading && !records.length ? (
          <p className="panel-description">Memuat riwayat...</p>
        ) : list.length ? (
          <div className="history-list">
            {list.map((r, i) => (
              <ResultItem
                key={r.id}
                record={r}
                rank={sort === "skor" && r.score != null ? i + 1 : null}
                onRemove={remove}
              />
            ))}
          </div>
        ) : records.length ? (
          <div className="empty-state">
            <span>▤</span>
            <strong>Tidak ada hasil</strong>
            <p>Ubah kata kunci atau filter pencarian.</p>
          </div>
        ) : (
          <div className="empty-state">
            <span>▤</span>
            <strong>Belum ada riwayat seleksi</strong>
            <p>Dokumen CV yang diunggah akan tercatat di halaman ini.</p>
          </div>
        )}

      </section>
    </>
  );
}
