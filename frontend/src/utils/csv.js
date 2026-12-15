import { byScoreDesc } from "./format.js";

const esc = (v) => {
  const s = v === null || v === undefined ? "" : String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

export function recordsToCsv(records) {
  const featureKeys = [...new Set(records.flatMap((r) => Object.keys(r.features || {})))];
  const head = [
    "rank", "file", "nama", "email", "pred_label", "score",
    "p_cocok", "p_cukup", "p_kurang", ...featureKeys, "source", "warnings", "error",
  ];
  const rows = [...records].sort(byScoreDesc).map((r, i) => [
    i + 1, r.file, r.nama, r.email, r.label, r.score,
    r.p_cocok, r.p_cukup, r.p_kurang,
    ...featureKeys.map((k) => r.features?.[k]),
    r.source, (r.warnings || []).join("; "), r.error,
  ]);
  return "\ufeff" + [head, ...rows].map((row) => row.map(esc).join(",")).join("\n");
}

export function downloadCsv(records, filename = "ranked.csv") {
  const blob = new Blob([recordsToCsv(records)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
