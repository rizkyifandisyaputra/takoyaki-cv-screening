import { useToast } from "../context/ToastContext.jsx";
import { downloadResultFile } from "../services/cvService.js";
import { FEATURE_LABELS, categoryText, formatMonths, formatUsd, formatValue, sourceText } from "../utils/format.js";

const PROBS = [
  ["cocok", "p_cocok"],
  ["cukup", "p_cukup"],
  ["kurang", "p_kurang"],
];

export default function ResultDetail({ record }) {
  const showToast = useToast();

  const handleDownload = async () => {
    try {
      await downloadResultFile(record.id, record.file);
    } catch (err) {
      showToast(err.message);
    }
  };

  const download = (
    <button type="button" className="ghost-btn" onClick={handleDownload}>
      Unduh CV asli
    </button>
  );

  if (record.error) {
    return (
      <div className="result-detail">
        <p className="form-error">{record.error}</p>
        {download}
      </div>
    );
  }

  const { detail, usage } = record;
  const meta = [
    ["Email", record.email],
    ["Telepon", record.telepon],
    ["Kota", record.kota],
    ["Kecamatan", detail?.kecamatan],
    ["Kategori lokasi", record.lokasi_kategori],
    ["Pendidikan", detail?.jenjang_pendidikan],
    ["Cara membaca CV", sourceText(record.source)],
    ["Metode dipilih", record.method === "llm" ? "LLM (DeepSeek)" : "Aturan"],
  ];

  return (
    <div className="result-detail">
      {download}

      {record.method === "llm" && record.source === "rule_based_fallback" && (
        <div className="notice warn">
          Metode LLM dipilih, tetapi LLM gagal atau tidak menemukan pekerjaan, jadi CV ini dibaca dengan aturan. Cek kunci
          OPENROUTER_API_KEY di <code>api\.env</code> dan lihat jendela "CV API scoring" untuk alasannya.
        </div>
      )}

      <div className="detail-meta">
        {meta.map(([label, value]) => (
          <div key={label}>
            <small>{label}</small>
            <span>{formatValue(value)}</span>
          </div>
        ))}
      </div>

      <h4>Peluang tiap label</h4>
      <div className="prob-list">
        {PROBS.map(([label, field]) => {
          const pct = Math.round((record[field] ?? 0) * 100);
          return (
            <div className="prob-row" key={label}>
              <span>{label}</span>
              <div className="prob-bar">
                <i className={label} style={{ width: `${pct}%` }}></i>
              </div>
              <span>{pct}%</span>
            </div>
          );
        })}
      </div>

      {detail?.jobs?.length > 0 && (
        <>
          <h4>Riwayat pekerjaan yang terbaca</h4>
          <ul className="job-list">
            {detail.jobs.map((j, i) => (
              <li key={i}>
                <strong>{j.line}</strong>
                <small>
                  {formatMonths(j.months)} · {categoryText(j.category)}
                  {j.current ? " · masih bekerja" : ""}
                  {j.weak ? " · petunjuk lemah" : ""}
                </small>
              </li>
            ))}
          </ul>
        </>
      )}

      {detail?.skills?.length > 0 && (
        <>
          <h4>Skill yang terbaca (LLM)</h4>
          <div className="chip-row">
            {detail.skills.map((s, i) => (
              <span className="chip" key={i}>
                {s}
              </span>
            ))}
          </div>
        </>
      )}

      {detail?.ketersediaan_teks && (
        <>
          <h4>Ketersediaan (tertulis di CV)</h4>
          <p className="panel-description">{detail.ketersediaan_teks}</p>
        </>
      )}

      {record.warnings.length > 0 && (
        <>
          <h4>Peringatan</h4>
          <ul className="warn-list">
            {record.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </>
      )}

      <h4>Fitur yang dibaca dari CV</h4>
      <div className="feature-grid">
        {Object.entries(record.features).map(([key, value]) => (
          <div className="feature-item" key={key}>
            <small>{FEATURE_LABELS[key] || key}</small>
            <strong>{formatValue(value)}</strong>
          </div>
        ))}
      </div>

      {usage && (
        <>
          <h4>Pemakaian LLM</h4>
          <div className="detail-meta">
            <div>
              <small>Model</small>
              <span>{formatValue(usage.model)}</span>
            </div>
            <div>
              <small>Token masuk</small>
              <span>{formatValue(usage.prompt_tokens)}</span>
            </div>
            <div>
              <small>Token keluar</small>
              <span>{formatValue(usage.completion_tokens)}</span>
            </div>
            <div>
              <small>Biaya</small>
              <span>
                {formatUsd(usage.cost_usd)}
                {usage.cost_estimated ? " (perkiraan)" : ""}
              </span>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
