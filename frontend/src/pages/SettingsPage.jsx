import { useCallback, useEffect, useState } from "react";
import DecisionChip from "../components/DecisionChip.jsx";
import { useToast } from "../context/ToastContext.jsx";
import { getCriteria, rankCandidates } from "../services/cvService.js";
import {
  DEFAULT_CRITERIA,
  LOKASI_OPTIONS,
  SHIFT_OPTIONS,
  TIPE_OPTIONS,
  fromForm,
  toForm,
} from "../utils/criteria.js";

function NumberField({ label, hint, value, onChange, max }) {
  return (
    <div className="field">
      <label>{label}</label>
      <input type="number" min="0" max={max} step="any" value={value} onChange={onChange} />
      {hint && <small>{hint}</small>}
    </div>
  );
}

function CheckGroup({ options, selected, onToggle }) {
  return (
    <div className="check-row">
      {options.map(([value, label]) => {
        const on = selected.includes(value);
        return (
          <label key={value} className={on ? "on" : ""}>
            <input type="checkbox" checked={on} onChange={() => onToggle(value)} />
            {label}
          </label>
        );
      })}
    </div>
  );
}

function ScoreRow({ label, value }) {
  return (
    <div className="prob-row">
      <span>{label}</span>
      <div className="prob-bar">
        <i style={{ width: `${Math.max(0, Math.min(100, value ?? 0))}%` }}></i>
      </div>
      <span>{value ?? "-"}</span>
    </div>
  );
}

function RankRow({ item }) {
  const [open, setOpen] = useState(false);
  const note =
    item.status === "dinilai"
      ? `Kriteria ${item.skor_kriteria} · Model ${item.skor_model}`
      : item.alasan?.[0] || "";

  return (
    <div className="result-block">
      <div className="history-item">
        <span className="rank">{item.peringkat != null ? `#${item.peringkat}` : "–"}</span>
        <div className="history-info">
          <strong title={item.nama}>{item.nama || `CV ${item.id}`}</strong>
          <small>{note}</small>
        </div>
        {item.skor_akhir != null && <span className="score-num">{item.skor_akhir}</span>}
        <DecisionChip label={item.label_keputusan} />
        <button type="button" className="link-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Tutup" : "Detail"}
        </button>
      </div>

      {open && (
        <div className="result-detail">
          {item.status === "dinilai" || item.status === "tidak_memenuhi_syarat" ? (
            <>
              <h4>Rincian skor (0-100)</h4>
              <div className="prob-list">
                <ScoreRow label="Kriteria" value={item.skor_kriteria} />
                <ScoreRow label="Model" value={item.skor_model} />
                <ScoreRow label="Profil" value={item.skor_profil} />
              </div>
              <p className="panel-description">
                Skor profil adalah skor sebelum dibatasi syarat wajib (label profil: {item.label_profil}).
              </p>
            </>
          ) : null}

          <h4>{item.status === "gagal_baca" ? "Keterangan" : "Alasan"}</h4>
          <ul className="reason-list">
            {(item.alasan || []).map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>

          {item.peringatan?.length > 0 && (
            <>
              <h4>Peringatan</h4>
              <ul className="warn-list">
                {item.peringatan.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function SettingsPage() {
  const showToast = useToast();
  const [form, setForm] = useState(() => toForm(DEFAULT_CRITERIA));
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Buka halaman: muat kriteria tersimpan, lalu hitung peringkat
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const f = toForm(await getCriteria());
        if (cancelled) return;
        setForm(f);
        const out = await rankCandidates(fromForm(f), false);
        if (!cancelled) setData(out);
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const run = useCallback(
    async (criteria) => {
      setLoading(true);
      setError("");
      try {
        setData(await rankCandidates(criteria, true));
        showToast("Kriteria disimpan dan peringkat diperbarui.");
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    },
    [showToast]
  );

  const setField = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const toggle = (key) => (value) =>
    setForm((f) => ({
      ...f,
      [key]: f[key].includes(value) ? f[key].filter((v) => v !== value) : [...f[key], value],
    }));

  const apply = () => {
    try {
      run(fromForm(form));
    } catch (err) {
      setError(err.message);
    }
  };
  const reset = () => {
    setForm(toForm(DEFAULT_CRITERIA));
    run(DEFAULT_CRITERIA);
  };

  const ranking = data?.ranking || [];
  const count = (label) => ranking.filter((r) => r.label_keputusan === label).length;

  return (
    <>
      <section className="inner-page">
        <h2>Kriteria Penilaian</h2>
        <p>
          Skor akhir menggabungkan skor kriteria dan skor model. Syarat wajib yang tidak terpenuhi menurunkan kandidat
          ke bawah, tetapi tetap ditampilkan. CV tidak dibaca ulang, jadi hasilnya muncul seketika.
        </p>

        <div className="criteria">
          <div className="criteria-section">
            <h3>Syarat wajib</h3>
            <div className="field-grid">
              <NumberField
                label="Min. pengalaman F&B (bulan)"
                value={form.min_pengalaman_fnb_bulan}
                onChange={setField("min_pengalaman_fnb_bulan")}
                max="600"
              />
              <NumberField
                label="Min. pengalaman total (bulan)"
                value={form.min_pengalaman_total_bulan}
                onChange={setField("min_pengalaman_total_bulan")}
                max="600"
              />
              <NumberField
                label="Min. skill relevan"
                hint="0 sampai 8"
                value={form.min_skill_relevan}
                onChange={setField("min_skill_relevan")}
                max="8"
              />
              <NumberField
                label="Maks. pindah kerja cepat"
                hint="Lebih dari ini tidak memenuhi syarat"
                value={form.maks_pindah_cepat}
                onChange={setField("maks_pindah_cepat")}
              />
            </div>

            <div className="field">
              <span className="field-title">Wajib bisa kerja weekend</span>
              <div className="check-row">
                <label className={form.wajib_bisa_weekend ? "on" : ""}>
                  <input
                    type="checkbox"
                    checked={form.wajib_bisa_weekend}
                    onChange={(e) => setForm((f) => ({ ...f, wajib_bisa_weekend: e.target.checked }))}
                  />
                  Ya, wajib
                </label>
              </div>
            </div>
            <div className="field">
              <span className="field-title">Shift wajib tersedia</span>
              <CheckGroup options={SHIFT_OPTIONS} selected={form.shift_wajib} onToggle={toggle("shift_wajib")} />
            </div>
            <div className="field">
              <span className="field-title">Lokasi yang diizinkan</span>
              <CheckGroup options={LOKASI_OPTIONS} selected={form.lokasi_diizinkan} onToggle={toggle("lokasi_diizinkan")} />
            </div>
            <div className="field">
              <span className="field-title">Tipe kerja yang diizinkan</span>
              <CheckGroup
                options={TIPE_OPTIONS}
                selected={form.tipe_kerja_diizinkan}
                onToggle={toggle("tipe_kerja_diizinkan")}
              />
            </div>
          </div>

          <div className="criteria-section">
            <h3>Bobot dan ambang skor</h3>
            <div className="field">
              <label htmlFor="bobot">
                Bobot skor: kriteria {form.bobot_pct}% · model {100 - form.bobot_pct}%
              </label>
              <input
                id="bobot"
                type="range"
                min="0"
                max="100"
                step="5"
                value={form.bobot_pct}
                onChange={(e) => setForm((f) => ({ ...f, bobot_pct: Number(e.target.value) }))}
              />
            </div>
            <div className="field-grid">
              <NumberField
                label="Ambang 'Cocok' (skor minimal)"
                value={form.ambang_cocok}
                onChange={setField("ambang_cocok")}
                max="100"
              />
              <NumberField
                label="Ambang 'Cukup' (skor minimal)"
                hint="Harus lebih kecil dari ambang Cocok"
                value={form.ambang_cukup}
                onChange={setField("ambang_cukup")}
                max="100"
              />
            </div>
          </div>
        </div>

        <div className="action-row">
          <button type="button" className="apply-btn" onClick={apply} disabled={loading}>
            {loading ? "Menghitung..." : "Terapkan dan urutkan"}
          </button>
          <button type="button" className="ghost-btn" onClick={reset} disabled={loading}>
            Kembalikan ke bawaan
          </button>
        </div>
        {error && <p className="form-error">{error}</p>}

        <h2 className="sub-heading">Hasil Peringkat</h2>
        {data && (
          <p className="panel-description">
            {ranking.length} kandidat: {count("Cocok")} cocok, {count("Cukup")} cukup, {count("Kurang")} kurang,{" "}
            {count("Tidak Memenuhi Syarat")} tidak memenuhi syarat, {count("Gagal Baca")} gagal baca.
          </p>
        )}

        {ranking.length > 0 ? (
          <div className="history-list">
            {ranking.map((item) => (
              <RankRow key={item.id} item={item} />
            ))}
          </div>
        ) : (
          !loading && (
            <div className="empty-state">
              <span>▤</span>
              <strong>Belum ada kandidat</strong>
              <p>Unggah CV di menu Masukan PDF, lalu peringkatnya muncul di sini.</p>
            </div>
          )
        )}

        {data?.catatan && <p className="panel-description">{data.catatan}</p>}

      </section>
    </>
  );
}
