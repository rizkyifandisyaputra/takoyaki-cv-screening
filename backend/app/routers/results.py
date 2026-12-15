import os
from datetime import timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import MAX_FILES, MAX_UPLOAD_MB
from ..database import get_db
from ..models import CVResult, User, now
from ..security import get_current_user
from ..services import scoring_client, storage

router = APIRouter(tags=["cv"])
ALLOWED = {".pdf", ".txt", ".docx", ".png", ".jpg", ".jpeg"}


def iso(dt) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat()


def to_record(r: CVResult) -> dict:
    """Bentuk data yang dibaca frontend."""
    return {
        "id": r.id,
        "file": r.file,
        "nama": r.nama,
        "email": r.email,
        "telepon": r.telepon,
        "kota": r.kota,
        "lokasi_kategori": r.lokasi_kategori,
        "label": r.label,
        "score": r.score,
        "p_cocok": r.p_cocok,
        "p_cukup": r.p_cukup,
        "p_kurang": r.p_kurang,
        "features": r.features or {},
        "source": r.source,
        "warnings": r.warnings or [],
        "error": r.error or "",
        "method": r.method,
        "detail": (r.extra or {}).get("detail"),
        "usage": (r.extra or {}).get("usage"),
        "time": iso(r.created_at),
    }


def _own(db: Session, user: User, result_id: int) -> CVResult:
    row = db.get(CVResult, result_id)
    if not row or row.user_id != user.id:  # data milik user lain dianggap tidak ada
        raise HTTPException(404, "Data tidak ditemukan.")
    return row


@router.get("/results")
def list_results(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(
        select(CVResult)
        .where(CVResult.user_id == user.id)
        .order_by(CVResult.created_at.desc(), CVResult.id.asc())
    ).all()
    return [to_record(r) for r in rows]


@router.post("/analyze", status_code=201)
async def analyze(
    files: list[UploadFile] = File(...),
    method: str = Query("rules", pattern="^(rules|llm)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Maksimal {MAX_FILES} file per unggahan.")

    prepared = []
    for f in files:
        name = os.path.basename(f.filename or "cv")
        ext = os.path.splitext(name)[1].lower()
        if ext not in ALLOWED:
            raise HTTPException(400, f"{name}: format harus PDF, TXT, DOCX, PNG, atau JPG.")
        content = await f.read()
        if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(400, f"{name} melebihi batas {MAX_UPLOAD_MB} MB.")
        prepared.append((name, content, f.content_type or "application/octet-stream"))

    try:
        items = await scoring_client.score_batch(prepared, method)
    except scoring_client.ScoringError as exc:
        raise HTTPException(503, str(exc))

    # Cocokkan hasil dengan isi file aslinya (lewat nama file) agar CV asli ikut tersimpan
    contents: dict[str, list[tuple[bytes, str]]] = {}
    for name, content, ctype in prepared:
        contents.setdefault(name, []).append((content, ctype))

    created = now()

    rows = []
    for it in items:
        name = it.get("file") or "cv"
        queue = contents.get(name)
        stored = ""
        if queue:
            data, ctype = queue.pop(0)
            stored = await run_in_threadpool(storage.save, user.id, name, data, ctype)

        row = CVResult(
            user_id=user.id,
            file=name,
            stored_path=stored,
            nama=it.get("nama") or "",
            email=it.get("email") or "",
            telepon=it.get("telepon") or "",
            kota=it.get("kota") or "",
            lokasi_kategori=it.get("lokasi_kategori") or "",
            label=it.get("pred_label") or "ERROR",
            score=it.get("score"),
            p_cocok=it.get("p_cocok"),
            p_cukup=it.get("p_cukup"),
            p_kurang=it.get("p_kurang"),
            features=it.get("features") or {},
            source=it.get("source") or "",
            warnings=it.get("warnings") or [],
            error=it.get("error") or "",
            method=method,
            extra=({"detail": it.get("detail"), "usage": it.get("usage")} if (it.get("detail") or it.get("usage")) else None),
            created_at=created,
        )
        db.add(row)
        rows.append(row)

    db.commit()
    for r in rows:
        db.refresh(r)
    return {"records": [to_record(r) for r in rows]}


@router.get("/results/{result_id}/file")
def download_file(result_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = _own(db, user, result_id)
    return storage.serve(row.stored_path, row.file)


@router.delete("/results/{result_id}", status_code=204)
def delete_one(result_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = _own(db, user, result_id)
    path = row.stored_path
    db.delete(row)
    db.commit()
    storage.delete(path)
    return Response(status_code=204)


@router.delete("/results", status_code=204)
def delete_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(CVResult).where(CVResult.user_id == user.id)).all()
    paths = [r.stored_path for r in rows]
    for r in rows:
        db.delete(r)
    db.commit()
    for p in paths:
        storage.delete(p)
    return Response(status_code=204)
