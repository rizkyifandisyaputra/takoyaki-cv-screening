export const DEFAULT_CRITERIA = {
  min_pengalaman_fnb_bulan: 0,
  min_pengalaman_total_bulan: 0,
  min_skill_relevan: 0,
  maks_pindah_cepat: 3,
  wajib_bisa_weekend: false,
  shift_wajib: [],
  lokasi_diizinkan: ["area_cabang", "sekitar"],
  tipe_kerja_diizinkan: ["full_time", "part_time", "tidak_ada"],
  bobot_kriteria: 0.55,
  bobot_model: 0.45,
  ambang_cocok: 72,
  ambang_cukup: 48,
};

export const SHIFT_OPTIONS = [
  ["pagi", "Pagi"],
  ["siang", "Siang"],
  ["malam", "Malam"],
];
export const LOKASI_OPTIONS = [
  ["area_cabang", "Area cabang"],
  ["sekitar", "Sekitar"],
  ["jauh", "Jauh"],
];
export const TIPE_OPTIONS = [
  ["full_time", "Full time"],
  ["part_time", "Part time"],
  ["tidak_ada", "Tidak disebutkan"],
];

const NUMBER_FIELDS = [
  "min_pengalaman_fnb_bulan",
  "min_pengalaman_total_bulan",
  "min_skill_relevan",
  "maks_pindah_cepat",
  "ambang_cocok",
  "ambang_cukup",
];

export function toForm(criteria) {
  const k = { ...DEFAULT_CRITERIA, ...(criteria || {}) };
  const total = Number(k.bobot_kriteria) + Number(k.bobot_model);
  const pct = total > 0 ? Math.round((Number(k.bobot_kriteria) / total) * 100) : 55;
  return { ...k, bobot_pct: pct };
}

export function fromForm(form) {
  const out = {
    wajib_bisa_weekend: !!form.wajib_bisa_weekend,
    shift_wajib: form.shift_wajib,
    lokasi_diizinkan: form.lokasi_diizinkan,
    tipe_kerja_diizinkan: form.tipe_kerja_diizinkan,
  };
  for (const key of NUMBER_FIELDS) {
    const n = Number(form[key]);
    if (form[key] === "" || !Number.isFinite(n) || n < 0) throw new Error("Isi semua angka dengan benar (tidak boleh kosong atau negatif).");
    out[key] = n;
  }
  out.min_skill_relevan = Math.min(8, Math.round(out.min_skill_relevan));
  out.maks_pindah_cepat = Math.round(out.maks_pindah_cepat);
  if (out.ambang_cocok > 100 || out.ambang_cukup > 100) throw new Error("Ambang skor maksimal 100.");
  if (out.ambang_cukup >= out.ambang_cocok) throw new Error("Ambang 'cukup' harus lebih kecil dari ambang 'cocok'.");
  if (!out.lokasi_diizinkan.length) throw new Error("Pilih minimal satu lokasi yang diizinkan.");
  if (!out.tipe_kerja_diizinkan.length) throw new Error("Pilih minimal satu tipe kerja yang diizinkan.");

  const pct = Number(form.bobot_pct);
  out.bobot_kriteria = Math.round(pct) / 100;
  out.bobot_model = Math.round(100 - pct) / 100;
  return out;
}
