"""Penilai kandidat hibrida (USULAN PERBAIKAN dari hybrid_scorer.py).

Perubahan dibanding versi tim ditandai dengan komentar [USULAN]. Rumus skor kriteria, bobot, dan ambang bawaan TIDAK diubah.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd

DEFAULT_NUM_FEATURES: List[str] = [
    "jumlah_pekerjaan", "pengalaman_total_bulan", "pengalaman_fnb_bulan", "pengalaman_abu_abu_bulan",
    "rata_lama_kerja_bulan", "jumlah_pindah_cepat", "jumlah_pekerjaan_petunjuk_lemah", "jumlah_skill_relevan",
    "ketersediaan_ada", "shift_pagi", "shift_siang", "shift_malam", "bisa_weekend",
]
DEFAULT_CAT_FEATURES: List[str] = ["lokasi_kategori", "tipe_kerja"]

VALID_LOKASI = {"area_cabang", "sekitar", "jauh"}
VALID_TIPE_KERJA = {"full_time", "part_time", "tidak_ada"}

# [USULAN] konstanta baru
MAKS_SKILL = 8                      
AMBANG_TEKS = 200                   
TIDAK_DISEBUTKAN = ("rata_lama_kerja_bulan", "shift_pagi", "shift_siang", "shift_malam", "bisa_weekend")
LABEL_GAGAL = "Gagal Baca"
LABEL_TIDAK_LOLOS = "Tidak Memenuhi Syarat"
BOBOT_KELAS = {"cocok": 100.0, "cukup": 55.0, "kurang": 15.0}   


@dataclass
class KriteriaOwner:
    """Aturan bisnis dan ambang batas kelayakan kandidat dari pemilik usaha."""

    min_pengalaman_fnb_bulan: float = 0.0
    min_pengalaman_total_bulan: float = 0.0
    min_skill_relevan: int = 0
    maks_pindah_cepat: int = 3
    wajib_bisa_weekend: bool = False
    shift_wajib: List[str] = field(default_factory=list)
    lokasi_diizinkan: List[str] = field(default_factory=lambda: ["area_cabang", "sekitar"])
    tipe_kerja_diizinkan: List[str] = field(default_factory=lambda: ["full_time", "part_time", "tidak_ada"])
    bobot_kriteria: float = 0.55
    bobot_model: float = 0.45
    ambang_cocok: float = 72.0
    ambang_cukup: float = 48.0

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "KriteriaOwner":
        if not data:
            return cls()
        valid_fields = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in valid_fields})


class HybridCVScorer:
    """Validasi keterbacaan -> syarat wajib -> skor kriteria -> skor model (Random Forest) -> skor akhir."""

    def __init__(self, kriteria: Optional[KriteriaOwner] = None, model_rf: Any = None,
                 fitur_num: Optional[Sequence[str]] = None, fitur_cat: Optional[Sequence[str]] = None,
                 model_path: Optional[str] = None) -> None:
        self.kriteria = kriteria or KriteriaOwner()
        self.fitur_num = list(fitur_num) if fitur_num is not None else list(DEFAULT_NUM_FEATURES)
        self.fitur_cat = list(fitur_cat) if fitur_cat is not None else list(DEFAULT_CAT_FEATURES)
        self.model_rf = model_rf
        if self.model_rf is None and model_path:
            bundle = joblib.load(model_path)
            self.model_rf = bundle["model"]
            if fitur_num is None and "num" in bundle:
                self.fitur_num = list(bundle["num"])
            if fitur_cat is None and "cat" in bundle:
                self.fitur_cat = list(bundle["cat"])

    # ---------- util ----------
    @staticmethod
    def _to_float(val: Any, default: float = 0.0) -> float:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return default
        try:
            return float(val)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _to_int(val: Any, default: int = 0) -> int:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return default
        try:
            return int(round(float(val)))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _nz(clean_row: Dict[str, Any], col: str) -> float:
        """[USULAN] nilai numerik; 'tidak disebutkan' (NaN) dihitung 0 hanya untuk keperluan poin."""
        v = clean_row.get(col, 0.0)
        return 0.0 if v is None or (isinstance(v, float) and np.isnan(v)) else float(v)

    @staticmethod
    def _tidak_ada(clean_row: Dict[str, Any], col: str) -> bool:
        v = clean_row.get(col)
        return v is None or (isinstance(v, float) and np.isnan(v))

    # ---------- normalisasi ----------
    def _normalisasi_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        clean: Dict[str, Any] = {}
        for col in self.fitur_num:
            if col in TIDAK_DISEBUTKAN:
                clean[col] = self._to_float(row.get(col), np.nan)      # [USULAN] kosong tetap kosong (sama seperti saat pelatihan)
            else:
                clean[col] = self._to_float(row.get(col, 0.0), 0.0)
        if "jumlah_skill_relevan" in clean:
            clean["jumlah_skill_relevan"] = min(clean["jumlah_skill_relevan"], float(MAKS_SKILL))   # [USULAN] cap
        lokasi = str(row.get("lokasi_kategori") or "sekitar").strip().lower()
        clean["lokasi_kategori"] = lokasi if lokasi in VALID_LOKASI else "sekitar"
        tipe = str(row.get("tipe_kerja") or "tidak_ada").strip().lower()
        clean["tipe_kerja"] = tipe if tipe in VALID_TIPE_KERJA else "tidak_ada"
        return clean

    def _siapkan_dataframe(self, clean_row: Dict[str, Any]) -> pd.DataFrame:
        ordered_cols = self.fitur_num + self.fitur_cat
        df = pd.DataFrame({col: [clean_row.get(col)] for col in ordered_cols})
        for col in self.fitur_num:
            df[col] = pd.to_numeric(df[col], errors="coerce")        # [USULAN] tanpa fillna(0): imputer model mengisi -1 seperti saat pelatihan
        for col in self.fitur_cat:
            df[col] = df[col].astype(str)
        return df

    # ---------- keterbacaan ----------
    def _deteksi_gagal_baca(self, raw_row: Dict[str, Any], clean_row: Dict[str, Any]) -> Tuple[bool, str]:
        status = str(raw_row.get("_status") or raw_row.get("status_baca") or "").strip().lower()
        if status in {"gagal", "gagal_baca", "error", "empty"}:
            return True, "Pengekstrak menandai CV ini gagal dibaca."
        panjang = raw_row.get("panjang_teks")
        panjang = None if panjang is None or (isinstance(panjang, float) and np.isnan(panjang)) else self._to_int(panjang)
        if panjang is not None and panjang < AMBANG_TEKS:
            return True, f"Teks CV terlalu pendek ({panjang} karakter); kemungkinan gagal dibaca."
        # [USULAN] identitas (nama/email) TIDAK lagi membatalkan deteksi: nama terbaca belum berarti isi CV terbaca
        sinyal = any(self._nz(clean_row, k) > 0 for k in (
            "jumlah_pekerjaan", "pengalaman_total_bulan", "pengalaman_fnb_bulan", "pengalaman_abu_abu_bulan",
            "jumlah_skill_relevan", "ketersediaan_ada"))
        if not sinyal and panjang is None:
            return True, ("Tidak ada pekerjaan, pengalaman, skill relevan, maupun ketersediaan yang terbaca. "
                          "Bisa berarti CV kosong atau gagal dibaca, bukan berarti kandidat tidak cocok.")
        return False, ""

    # ---------- syarat wajib ----------
    def _evaluasi_kriteria_wajib(self, clean_row: Dict[str, Any]) -> Tuple[bool, List[str], List[str]]:
        alasan: List[str] = []
        peringatan: List[str] = []
        k = self.kriteria

        lokasi = clean_row["lokasi_kategori"]
        if k.lokasi_diizinkan and lokasi not in k.lokasi_diizinkan:
            alasan.append(f"Lokasi '{lokasi}' di luar area yang diizinkan ({', '.join(k.lokasi_diizinkan)})")
        tipe = clean_row["tipe_kerja"]
        if k.tipe_kerja_diizinkan and tipe not in k.tipe_kerja_diizinkan:
            alasan.append(f"Tipe kerja '{tipe}' tidak sesuai ({', '.join(k.tipe_kerja_diizinkan)})")

        if k.wajib_bisa_weekend:
            if self._tidak_ada(clean_row, "bisa_weekend"):
                peringatan.append("Kesediaan kerja weekend tidak disebutkan di CV; perlu dikonfirmasi.")   # [USULAN] bukan 'tidak bisa'
            elif self._to_int(clean_row["bisa_weekend"]) == 0:
                alasan.append("Wajib bersedia kerja di akhir pekan (weekend)")

        for shift in k.shift_wajib:
            s_key = f"shift_{shift.strip().lower()}"
            if s_key in clean_row:
                if self._tidak_ada(clean_row, s_key):
                    peringatan.append(f"Ketersediaan shift {shift} tidak disebutkan di CV; perlu dikonfirmasi.")
                elif self._to_int(clean_row[s_key]) == 0:
                    alasan.append(f"Tidak tersedia untuk shift {shift}")

        fnb = self._nz(clean_row, "pengalaman_fnb_bulan")
        if fnb < k.min_pengalaman_fnb_bulan:
            alasan.append(f"Pengalaman F&B {fnb:.0f} bln < minimal {k.min_pengalaman_fnb_bulan:.0f} bln")
        tot = self._nz(clean_row, "pengalaman_total_bulan")
        if tot < k.min_pengalaman_total_bulan:
            alasan.append(f"Pengalaman total {tot:.0f} bln < minimal {k.min_pengalaman_total_bulan:.0f} bln")
        skill = self._to_int(clean_row["jumlah_skill_relevan"])
        if skill < k.min_skill_relevan:
            alasan.append(f"Skill relevan {skill} < minimal {k.min_skill_relevan}")
        pindah = self._to_int(clean_row["jumlah_pindah_cepat"])
        if pindah > k.maks_pindah_cepat:
            alasan.append(f"Frekuensi pindah kerja cepat ({pindah}x) melebihi batas ({k.maks_pindah_cepat}x)")
        return (len(alasan) == 0), alasan, peringatan

    # ---------- skor kriteria (rumus sama dengan versi tim) ----------
    def _hitung_skor_kriteria(self, clean_row: Dict[str, Any]) -> float:
        nz = lambda c: max(0.0, self._nz(clean_row, c))
        skor_fnb = min(22.0, (nz("pengalaman_fnb_bulan") / 18.0) * 22.0)
        skor_tot = min(10.0, (nz("pengalaman_total_bulan") / 24.0) * 10.0)
        skor_abu = min(3.0, (nz("pengalaman_abu_abu_bulan") / 12.0) * 3.0)
        poin_pengalaman = skor_fnb + skor_tot + skor_abu

        poin_skill = min(20.0, (nz("jumlah_skill_relevan") / 5.0) * 20.0)

        ketersediaan = 1.0 if nz("ketersediaan_ada") > 0 else 0.0
        jumlah_shift = sum(1.0 for s in ("shift_pagi", "shift_siang", "shift_malam") if nz(s) > 0)
        weekend = 1.0 if nz("bisa_weekend") > 0 else 0.0
        poin_jadwal = (ketersediaan * 5.0) + (jumlah_shift * 3.0) + (weekend * 6.0)

        lokasi_map = {"area_cabang": 10.0, "sekitar": 6.5, "jauh": 1.5}
        tipe_map = {"full_time": 5.0, "part_time": 4.0, "tidak_ada": 2.5}
        poin_lokasi_tipe = lokasi_map.get(clean_row["lokasi_kategori"], 5.0) + tipe_map.get(clean_row["tipe_kerja"], 2.5)

        poin_stabilitas = min(10.0, (nz("rata_lama_kerja_bulan") / 12.0) * 10.0)
        penalti_pindah = nz("jumlah_pindah_cepat") * 4.0
        penalti_lemah = nz("jumlah_pekerjaan_petunjuk_lemah") * 2.5

        total = (poin_pengalaman + poin_skill + poin_jadwal + poin_lokasi_tipe + poin_stabilitas
                 - penalti_pindah - penalti_lemah)
        return float(np.clip(total, 0.0, 100.0))

    # ---------- skor model ----------
    def _hitung_skor_model(self, clean_row: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
        if self.model_rf is None:
            raise RuntimeError("Model Random Forest belum dimuat (model_rf/model_path kosong).")   # [USULAN] tidak diam-diam 50
        df = self._siapkan_dataframe(clean_row)
        probs = self.model_rf.predict_proba(df)[0]
        classes = [str(c).lower() for c in getattr(self.model_rf, "classes_", ["cocok", "cukup", "kurang"])]
        proba_map = {cls: float(p) for cls, p in zip(classes, probs)}
        skor = sum(proba_map.get(cls, 0.0) * w for cls, w in BOBOT_KELAS.items())
        return float(np.clip(skor, 0.0, 100.0)), proba_map

    # ---------- keputusan ----------
    def _label_dari_skor(self, skor: float) -> str:
        if skor >= self.kriteria.ambang_cocok:
            return "Cocok"
        if skor >= self.kriteria.ambang_cukup:
            return "Cukup"
        return "Kurang"

    def nilai_kandidat(self, row: Dict[str, Any]) -> Dict[str, Any]:
        clean_row = self._normalisasi_row(row)

        gagal, alasan_gagal = self._deteksi_gagal_baca(row, clean_row)
        if gagal:
            return {"status": "gagal_baca", "label_keputusan": LABEL_GAGAL, "skor_akhir": None,
                    "skor_kriteria": None, "skor_model": None, "skor_profil": None, "label_profil": None,
                    "lolos_wajib": None, "alasan": [alasan_gagal], "peringatan": []}

        lolos_wajib, alasan_wajib, peringatan = self._evaluasi_kriteria_wajib(clean_row)
        if not any(self._nz(clean_row, k) > 0 for k in ("jumlah_pekerjaan", "pengalaman_total_bulan", "jumlah_skill_relevan", "ketersediaan_ada")):
            peringatan.append("CV terbaca tetapi tanpa pekerjaan, skill relevan, dan ketersediaan; dinilai apa adanya.")

        skor_kriteria = self._hitung_skor_kriteria(clean_row)
        skor_model, _ = self._hitung_skor_model(clean_row)

        total_bobot = self.kriteria.bobot_kriteria + self.kriteria.bobot_model
        w_k = self.kriteria.bobot_kriteria / total_bobot if total_bobot > 0 else 0.5
        w_m = self.kriteria.bobot_model / total_bobot if total_bobot > 0 else 0.5
        skor_gabungan = w_k * skor_kriteria + w_m * skor_model

        if not lolos_wajib:
            skor_akhir = min(skor_gabungan, max(0.0, self.kriteria.ambang_cukup - 1.0))
        else:
            skor_akhir = skor_gabungan
        skor_akhir = round(float(np.clip(skor_akhir, 0.0, 100.0)), 2)
        skor_profil = round(float(np.clip(skor_gabungan, 0.0, 100.0)), 2)

        return {
            "status": "dinilai" if lolos_wajib else "tidak_memenuhi_syarat",
            "label_keputusan": self._label_dari_skor(skor_akhir) if lolos_wajib else LABEL_TIDAK_LOLOS,   # [USULAN] label tersendiri
            "skor_akhir": skor_akhir,
            "skor_kriteria": round(skor_kriteria, 2),
            "skor_model": round(skor_model, 2),
            "skor_profil": skor_profil,                       # [USULAN] skor sebelum dibatasi syarat wajib
            "label_profil": self._label_dari_skor(skor_profil),
            "lolos_wajib": lolos_wajib,
            "alasan": alasan_wajib if alasan_wajib else ["Memenuhi seluruh kriteria wajib"],
            "peringatan": peringatan,
        }

    def nilai_batch(self, rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [self.nilai_kandidat(r) for r in rows]

    def nilai_dan_urutkan(self, rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """[USULAN] Nilai lalu urutkan. Setiap baris sebaiknya punya kunci 'id' (atau 'cv_id')."""
        hasil = []
        for i, r in enumerate(rows):
            h = self.nilai_kandidat(r)
            h["id"] = str(r.get("id", r.get("cv_id", i)))
            hasil.append(h)
        return rangkingkan(hasil)


def rangkingkan(hasil: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """[USULAN] Urutan deterministik. Aturan tertulis:
    1) kandidat yang dinilai dan lolos syarat wajib, 2) kandidat tidak memenuhi syarat wajib (tetap tampil, di bawah),
    3) gagal baca (tanpa peringkat). Dalam tiap kelompok: skor_akhir menurun, lalu skor_kriteria menurun, lalu id menaik."""
    tier = {"dinilai": 0, "tidak_memenuhi_syarat": 1, "gagal_baca": 2}
    urut = sorted(hasil, key=lambda h: (tier[h["status"]], -(h["skor_akhir"] or 0.0), -(h["skor_kriteria"] or 0.0), str(h.get("id", ""))))
    n = 0
    for h in urut:
        if h["status"] == "gagal_baca":
            h["peringkat"] = None
        else:
            n += 1
            h["peringkat"] = n
    return urut
