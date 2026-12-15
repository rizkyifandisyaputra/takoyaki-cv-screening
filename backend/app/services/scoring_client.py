"""
Penghubung ke API scoring milik DS / AE (folder api/, endpoint /health dan /score-batch).
Backend ini tidak menyentuh model: file dikirim ke API scoring lalu hasilnya disimpan.
"""
import httpx

from ..config import SCORING_API_URL, SCORING_TIMEOUT


class ScoringError(Exception):
    pass


class ScoringInvalid(Exception):
    """Permintaan ditolak API scoring karena isinya tidak valid (misalnya kriteria salah)."""


_DOWN = (
    f"Layanan analisis CV tidak dapat dihubungi di {SCORING_API_URL}. "
    "Pastikan API scoring sudah berjalan."
)


async def health() -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.get(f"{SCORING_API_URL}/health")
        res.raise_for_status()
        return res.json()
    except httpx.HTTPError:
        raise ScoringError(_DOWN)


async def score_batch(files: list[tuple[str, bytes, str]], method: str) -> list[dict]:
    """files: [(nama_file, isi, content_type)]. Mengembalikan daftar hasil (urut skor tertinggi)."""
    multipart = [("files", (name, content, ctype)) for name, content, ctype in files]
    try:
        async with httpx.AsyncClient(timeout=SCORING_TIMEOUT) as client:
            res = await client.post(f"{SCORING_API_URL}/score-batch", params={"method": method}, files=multipart)
        res.raise_for_status()
        return res.json()["ranked"]
    except httpx.HTTPStatusError as exc:
        raise ScoringError(f"Layanan analisis CV membalas error ({exc.response.status_code}).")
    except (httpx.HTTPError, KeyError, ValueError):
        raise ScoringError(_DOWN)


def _first_error(res: httpx.Response) -> str:
    try:
        err = res.json()["detail"][0]
        where = ".".join(str(x) for x in err.get("loc", [])[2:])
        msg = str(err.get("msg", "")).replace("Value error, ", "")
        return f"Kriteria tidak valid ({where}): {msg}" if where else f"Kriteria tidak valid: {msg}"
    except (ValueError, KeyError, IndexError, TypeError):
        return "Kriteria tidak valid."


async def rank(kriteria: dict, kandidat: list[dict]) -> dict:
    """Hitung ulang skor hibrida (kriteria owner + model) dari fitur yang sudah tersimpan. Maks. 50 kandidat."""
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(f"{SCORING_API_URL}/rank", json={"kriteria": kriteria, "kandidat": kandidat})
        if res.status_code == 422:
            raise ScoringInvalid(_first_error(res))
        res.raise_for_status()
        return res.json()
    except ScoringInvalid:
        raise
    except httpx.HTTPStatusError as exc:
        raise ScoringError(f"Layanan analisis CV membalas error ({exc.response.status_code}).")
    except (httpx.HTTPError, ValueError):
        raise ScoringError(_DOWN)
