"""Endpoint POST /rank: menilai ulang kandidat dengan kriteria owner, TANPA mengekstrak CV lagi.

Alur demo: unggah CV lewat /score-batch (ekstraksi sekali) -> frontend menyimpan 'features' tiap kandidat ->
tiap owner mengubah kriteria, frontend memanggil /rank dengan fitur yang sama -> peringkat dihitung ulang dalam milidetik.

Pemasangan di api.py (dua tempat):
    import rank_endpoint
    ...di dalam load_model(), setelah MODEL, NUM, CAT terisi:
        rank_endpoint.configure(MODEL, NUM, CAT)
    ...setelah app dibuat:
        app.include_router(rank_endpoint.router)
Nama modul penilai bisa diubah lewat variabel lingkungan SCORER_MODULE (bawaan: hybrid_scorer).
"""
import importlib
import os
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

_scorer = importlib.import_module(os.getenv("SCORER_MODULE", "hybrid_scorer"))
router = APIRouter(tags=["skor hibrida"])
_state: Dict[str, Any] = {"model": None, "num": None, "cat": None}
MAKS_KANDIDAT = 50


def configure(model, num, cat) -> None:
    _state.update(model=model, num=list(num), cat=list(cat))


class KriteriaIn(BaseModel):
    """Semua field opsional; yang tidak dikirim memakai nilai bawaan tim. Field di luar daftar ditolak (422),
    supaya salah ketik nama kriteria tidak diabaikan diam-diam."""
    model_config = {"extra": "forbid"}

    min_pengalaman_fnb_bulan: float = Field(0, ge=0, le=600)
    min_pengalaman_total_bulan: float = Field(0, ge=0, le=600)
    min_skill_relevan: int = Field(0, ge=0, le=8)
    maks_pindah_cepat: int = Field(3, ge=0, le=1000)
    wajib_bisa_weekend: bool = False
    shift_wajib: List[Literal["pagi", "siang", "malam"]] = []
    lokasi_diizinkan: List[Literal["area_cabang", "sekitar", "jauh"]] = ["area_cabang", "sekitar"]
    tipe_kerja_diizinkan: List[Literal["full_time", "part_time", "tidak_ada"]] = ["full_time", "part_time", "tidak_ada"]
    bobot_kriteria: float = Field(0.55, ge=0)
    bobot_model: float = Field(0.45, ge=0)
    ambang_cocok: float = Field(72.0, ge=0, le=100)
    ambang_cukup: float = Field(48.0, ge=0, le=100)

    @model_validator(mode="after")
    def _periksa(self):
        if self.bobot_kriteria + self.bobot_model <= 0:
            raise ValueError("bobot_kriteria + bobot_model harus lebih dari 0")
        if self.ambang_cukup >= self.ambang_cocok:
            raise ValueError("ambang_cukup harus lebih kecil dari ambang_cocok")
        return self


class KandidatIn(BaseModel):
    id: str = Field(..., min_length=1, max_length=100)
    nama: Optional[str] = Field(None, max_length=200)
    features: Dict[str, Any] = Field(..., description="15 fitur dari respons /score (boleh berisi null untuk 'tidak disebutkan').")
    status_ekstraksi: Optional[Literal["lengkap", "sebagian", "gagal_baca"]] = None
    panjang_teks: Optional[int] = Field(None, ge=0)


class PermintaanRank(BaseModel):
    kriteria: KriteriaIn = KriteriaIn()
    kandidat: List[KandidatIn] = Field(..., min_length=1, max_length=MAKS_KANDIDAT)


@router.post("/rank")
def rank(req: PermintaanRank):
    if _state["model"] is None:
        raise HTTPException(503, "Model belum dimuat. Panggil rank_endpoint.configure(MODEL, NUM, CAT) saat startup.")
    scorer = _scorer.HybridCVScorer(kriteria=_scorer.KriteriaOwner.from_dict(req.kriteria.model_dump()),
                                    model_rf=_state["model"], fitur_num=_state["num"], fitur_cat=_state["cat"])
    rows = []
    for k in req.kandidat:
        row = dict(k.features)
        row["id"] = k.id
        if k.status_ekstraksi == "gagal_baca":
            row["status_baca"] = "gagal_baca"
        if k.panjang_teks is not None:
            row["panjang_teks"] = k.panjang_teks
        rows.append(row)
    nama = {k.id: k.nama for k in req.kandidat}
    ranking = scorer.nilai_dan_urutkan(rows)
    for h in ranking:
        h["nama"] = nama.get(h["id"])
    return {"ranking": ranking, "kriteria_dipakai": req.kriteria.model_dump(),
            "catatan": "Skor adalah bahan pertimbangan, bukan keputusan perekrutan."}
