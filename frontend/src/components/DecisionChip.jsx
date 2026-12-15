const CLASS = {
  Cocok: "cocok",
  Cukup: "",
  Kurang: "kurang",
  "Tidak Memenuhi Syarat": "kurang",
  "Gagal Baca": "error",
};

export default function DecisionChip({ label }) {
  return <span className={`history-status ${CLASS[label] ?? "error"}`}>{label}</span>;
}
