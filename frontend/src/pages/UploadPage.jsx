import { useState } from "react";
import ResultItem from "../components/ResultItem.jsx";
import { useResults } from "../context/ResultsContext.jsx";
import { formatUsd } from "../utils/format.js";

const METHODS = [
  { value: "rules", title: "Aturan (gratis)", note: "Offline, tanpa biaya" },
  { value: "llm", title: "LLM (DeepSeek)", note: "Butuh kunci OpenRouter di api\\.env" },
];

export default function UploadPage() {
  const { analyze, processing } = useResults();
  const [method, setMethod] = useState("rules");
  const [message, setMessage] = useState("");
  const [results, setResults] = useState([]);

  const handleChange = async (event) => {
    const input = event.target;
    const files = Array.from(input.files);
    if (!files.length) return;
    const done = await analyze(files, method);
    if (done.length) {
      setResults(done);
      setMessage(`${files.length} file dipilih. Lihat daftar lengkap pada menu Riwayat.`);
    }
    input.value = ""; 
  };

  const busy = processing > 0;

  const usedLlm = results.some((r) => r.method === "llm");
  const nLlm = results.filter((r) => r.source === "llm").length;
  const nFallback = results.filter((r) => r.source === "rule_based_fallback").length;
  const cost = results.reduce((sum, r) => sum + (r.usage?.cost_usd || 0), 0);

  return (
    <>
      <section className="inner-page">
        <h2>Unggah CV Pelamar</h2>
        <p>
          Pilih satu atau beberapa dokumen CV (PDF, TXT, DOCX, PNG, atau JPG). File dikirim ke API untuk dibaca dan
          dinilai oleh model, lalu hasilnya tersimpan di Riwayat Seleksi.
        </p>

        <span className="field-label">Metode ekstraksi</span>
        <div className="method-picker" role="radiogroup" aria-label="Metode ekstraksi">
          {METHODS.map((m) => (
            <label key={m.value} className={method === m.value ? "on" : ""}>
              <input
                type="radio"
                name="method"
                value={m.value}
                checked={method === m.value}
                disabled={busy}
                onChange={() => setMethod(m.value)}
              />
              <strong>{m.title}</strong>
              <small>{m.note}</small>
            </label>
          ))}
        </div>

        <label className={`dropzone${busy ? " busy" : ""}`} htmlFor="pageCvInput">
          <span className="upload-symbol">↑</span>
          <strong>Pilih file CV untuk diunggah</strong>
          <small>Format PDF, TXT, DOCX, PNG, JPG · Maksimal 10 MB per file</small>
          <span className="choose-file">Pilih File</span>
        </label>
        <input
          type="file"
          id="pageCvInput"
          accept=".pdf,.txt,.docx,.png,.jpg,.jpeg"
          multiple
          hidden
          disabled={busy}
          onChange={handleChange}
        />
        <div id="pageSelectedFile" className="selected-file">
          {busy ? `Menganalisis ${processing} CV...` : message}
        </div>

        {results.length > 0 && (
          <>
            <h2 className="sub-heading">Hasil Analisis</h2>
            {usedLlm && (
              <div className={`notice${nFallback ? " warn" : ""}`}>
                {nFallback
                  ? `${nLlm} CV dibaca oleh LLM, ${nFallback} CV dibaca dengan aturan karena LLM gagal. Cek kunci OPENROUTER_API_KEY di api\\.env dan jendela "CV API scoring".`
                  : `Semua ${nLlm} CV dibaca oleh LLM. Perkiraan biaya: ${formatUsd(cost)}.`}
              </div>
            )}
            <div className="history-list">
              {results.map((r, i) => (
                <ResultItem key={r.id} record={r} rank={results.length > 1 && r.score != null ? i + 1 : null} />
              ))}
            </div>
          </>
        )}

      </section>
    </>
  );
}
