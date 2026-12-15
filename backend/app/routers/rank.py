from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CVResult, OwnerCriteria, User, now
from ..security import get_current_user
from ..services import scoring_client

router = APIRouter(tags=["peringkat"])

CHUNK = 50  # batas kandidat per permintaan /rank di API scoring
CATATAN = "Skor adalah bahan pertimbangan, bukan keputusan perekrutan."


class RankIn(BaseModel):
    kriteria: dict = {}
    simpan: bool = False  # true = simpan kriteria ini sebagai kriteria milik user


def _urutkan(items: list[dict]) -> list[dict]:
    """Urutkan ulang hasil gabungan beberapa permintaan. Aturannya sama dengan rangkingkan()
    di api/hybrid_scorer.py: dinilai, lalu tidak memenuhi syarat, lalu gagal baca; dalam tiap
    kelompok skor akhir menurun, skor kriteria menurun, id menaik."""
    tier = {"dinilai": 0, "tidak_memenuhi_syarat": 1, "gagal_baca": 2}
    urut = sorted(
        items,
        key=lambda h: (tier.get(h["status"], 2), -(h["skor_akhir"] or 0.0), -(h["skor_kriteria"] or 0.0), str(h["id"])),
    )
    n = 0
    for h in urut:
        if h["status"] == "gagal_baca":
            h["peringkat"] = None
        else:
            n += 1
            h["peringkat"] = n
    return urut


@router.get("/criteria")
def get_criteria(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.get(OwnerCriteria, user.id)
    return {"kriteria": row.data if row else None}


@router.post("/rank")
async def rank(body: RankIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(
        select(CVResult).where(CVResult.user_id == user.id).order_by(CVResult.created_at.desc(), CVResult.id.asc())
    ).all()

    kandidat = []
    for r in rows:
        k = {"id": str(r.id), "nama": r.nama or r.file, "features": r.features or {}}
        if r.label == "ERROR":
            k["status_ekstraksi"] = "gagal_baca"
        kandidat.append(k)

    # Tanpa kandidat pun kriteria tetap divalidasi lewat satu kandidat contoh
    kirim = kandidat or [{"id": "_cek", "features": {}, "status_ekstraksi": "gagal_baca"}]

    ranking: list[dict] = []
    kriteria_dipakai: dict = body.kriteria
    catatan = CATATAN
    try:
        for i in range(0, len(kirim), CHUNK):
            out = await scoring_client.rank(body.kriteria, kirim[i : i + CHUNK])
            ranking.extend(out["ranking"])
            kriteria_dipakai = out["kriteria_dipakai"]
            catatan = out.get("catatan", CATATAN)
    except scoring_client.ScoringInvalid as exc:
        raise HTTPException(400, str(exc))
    except scoring_client.ScoringError as exc:
        raise HTTPException(503, str(exc))

    if not kandidat:
        ranking = []
    elif len(kirim) > CHUNK:
        ranking = _urutkan(ranking)

    if body.simpan:
        row = db.get(OwnerCriteria, user.id)
        if row:
            row.data = kriteria_dipakai
            row.updated_at = now()
        else:
            db.add(OwnerCriteria(user_id=user.id, data=kriteria_dipakai))
        db.commit()

    return {"ranking": ranking, "kriteria_dipakai": kriteria_dipakai, "catatan": catatan}
