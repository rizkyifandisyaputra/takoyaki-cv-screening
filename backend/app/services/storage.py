"""
Penyimpanan file CV asli.
- Lokal (default): disimpan di folder uploads/ pada server.
- Supabase Storage: aktif kalau SUPABASE_URL dan SUPABASE_SERVICE_KEY diisi.
Nilai yang disimpan di database ("referensi") diawali "supabase:" untuk file di Supabase.
Kegagalan menyimpan file tidak membatalkan analisis: hasilnya tetap tersimpan.
"""
import mimetypes
import os
import uuid
from urllib.parse import quote

import httpx
from fastapi import HTTPException
from fastapi.responses import FileResponse, Response

from ..config import SUPABASE_BUCKET, SUPABASE_SERVICE_KEY, SUPABASE_URL, UPLOAD_DIR

USE_SUPABASE = bool(SUPABASE_URL and SUPABASE_SERVICE_KEY)
PREFIX = "supabase:"


def _headers() -> dict:
    return {"Authorization": f"Bearer {SUPABASE_SERVICE_KEY}", "apikey": SUPABASE_SERVICE_KEY}


def _url(key: str, authenticated: bool = False) -> str:
    base = f"{SUPABASE_URL}/storage/v1/object"
    return f"{base}/authenticated/{SUPABASE_BUCKET}/{key}" if authenticated else f"{base}/{SUPABASE_BUCKET}/{key}"


def save(user_id: int, filename: str, data: bytes, content_type: str) -> str:
    """Simpan file, kembalikan referensinya ("" kalau gagal)."""
    name = f"{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"

    if USE_SUPABASE:
        key = f"{user_id}/{name}"
        try:
            res = httpx.post(
                _url(key),
                content=data,
                headers={**_headers(), "Content-Type": content_type or "application/octet-stream", "x-upsert": "true"},
                timeout=60,
            )
            res.raise_for_status()
            return PREFIX + key
        except httpx.HTTPError:
            return ""

    folder = os.path.join(UPLOAD_DIR, str(user_id))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, "wb") as fh:
        fh.write(data)
    return path


def serve(ref: str, filename: str):
    """Kembalikan response unduhan untuk file tersimpan."""
    if ref.startswith(PREFIX):
        try:
            res = httpx.get(_url(ref[len(PREFIX):], authenticated=True), headers=_headers(), timeout=60)
            res.raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(404, "File CV tidak ditemukan di penyimpanan.")
        media = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        disposition = f"attachment; filename*=UTF-8''{quote(filename)}"
        return Response(res.content, media_type=media, headers={"Content-Disposition": disposition})

    if not ref or not os.path.exists(ref):
        raise HTTPException(404, "File CV tidak ditemukan di server.")
    return FileResponse(ref, filename=filename)


def delete(ref: str):
    if not ref:
        return
    if ref.startswith(PREFIX):
        try:
            httpx.request("DELETE", _url(ref[len(PREFIX):]), headers=_headers(), timeout=30)
        except httpx.HTTPError:
            pass
        return
    try:
        os.remove(ref)
    except OSError:
        pass
