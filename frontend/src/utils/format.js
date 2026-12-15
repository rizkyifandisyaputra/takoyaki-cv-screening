export const SUPPORTED_EXT = [".pdf", ".txt", ".docx", ".png", ".jpg", ".jpeg"];
export const MAX_FILE_MB = 10;

export const extOf = (name = "") => {
  const i = name.lastIndexOf(".");
  return i >= 0 ? name.slice(i).toLowerCase() : "";
};

const timeFmt = new Intl.DateTimeFormat("id-ID", {
  hour: "2-digit",
  minute: "2-digit",
  day: "numeric",
  month: "short",
});
export const formatTime = (iso) => timeFmt.format(new Date(iso));

export const byScoreDesc = (a, b) => (b.score ?? -1) - (a.score ?? -1);

export const labelText = (label) =>
  label === "ERROR" ? "Gagal" : label.charAt(0).toUpperCase() + label.slice(1);

export const formatValue = (v) => {
  if (v === null || v === undefined || v === "") return "-";
  if (typeof v === "boolean") return v ? "Ya" : "Tidak";
  return String(v);
};

export const FEATURE_LABELS = {
  jumlah_pekerjaan: "Jumlah pekerjaan",
  pengalaman_total_bulan: "Pengalaman total (bulan)",
  pengalaman_fnb_bulan: "Pengalaman F&B (bulan)",
  pengalaman_abu_abu_bulan: "Pengalaman abu-abu (bulan)",
  rata_lama_kerja_bulan: "Rata-rata lama kerja (bulan)",
  jumlah_pindah_cepat: "Pindah kerja cepat",
  jumlah_pekerjaan_petunjuk_lemah: "Pekerjaan petunjuk lemah",
  jumlah_skill_relevan: "Skill relevan",
  ketersediaan_ada: "Ketersediaan",
  shift_pagi: "Shift pagi",
  shift_siang: "Shift siang",
  shift_malam: "Shift malam",
  bisa_weekend: "Bisa weekend",
  lokasi_kategori: "Kategori lokasi",
  tipe_kerja: "Tipe kerja",
};

export const sourceText = (source) =>
  ({
    llm: "LLM (DeepSeek)",
    rule_based_fallback: "Aturan (LLM gagal, dialihkan)",
    rule_based: "Aturan",
  })[source] ||
  source ||
  "-";

export const categoryText = (c) => ({ fnb: "F&B", abu: "Abu-abu" })[c] || (c ? "Lainnya" : "-");

export const formatMonths = (m) => (m === null || m === undefined ? "lama kerja tidak diketahui" : `${m} bulan`);

export const formatUsd = (v) => `$${Number(v || 0).toFixed(4)}`;
