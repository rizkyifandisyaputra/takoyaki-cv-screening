"""
api.py -- ASAH Takoyaki CV pipeline as a REST API
=================================================
Run it:
    uvicorn api:app --host 0.0.0.0 --port 8000
Then open http://localhost:8000 in a browser for the demo
upload page, or http://localhost:8000/docs for the
interactive API docs (try the endpoints from the browser).

Endpoints:
  GET  /health        {"status": "ok", ...} -- is the model loaded?
  POST /score         one CV file -> label + score + the 15 features
  POST /score-batch   several CV files -> ranked list, best first
  GET  /              demo upload page (no frontend needed to test)

The LLM never scores anything. POST /score with
?method=llm converts the CV with DeepSeek (needs the
OPENROUTER_API_KEY environment variable); ?method=rules
(the default) uses the free offline extractor. Either way,
scoring is done by model_rf_cv.joblib, the Random Forest.

Request shape (multipart form, the way a browser upload works):
  curl -F "file=@cv.pdf" "http://localhost:8000/score?method=rules"
  curl -F "files=@a.pdf" -F "files=@b.pdf" http://localhost:8000/score-batch

Response shape, POST /score:
  {
    "file": "cv.pdf", "nama": "Sari Putri", "email": "...",
    "pred_label": "cocok", "score": 99.5,
    "p_cocok": 0.99, "p_cukup": 0.01, "p_kurang": 0.0,
    "features": { ... the 15 model features ... },
    "source": "llm", "warnings": []
  }

For a real frontend (React, Streamlit, anything that can
POST a file), that JSON is the whole contract: send a file,
get back a label and a score. CORS is open for local
development; restrict allow_origins before putting this
on a public server.
"""

import shutil
import sys
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_cv_v2 as rb
import predict_cv as pc
import rank_endpoint
from hybrid_scorer import HybridCVScorer, KriteriaOwner

app = FastAPI(title="ASAH Takoyaki CV Pipeline")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # demo only; restrict this in production
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(rank_endpoint.router)

MODEL, NUM, CAT = None, None, None
SUPPORTED = {".pdf", ".txt", ".docx", ".png", ".jpg", ".jpeg"}


@app.on_event("startup")
def load_model():
    global MODEL, NUM, CAT
    MODEL, NUM, CAT = pc.load_model(pc.DEFAULT_MODEL)
    rank_endpoint.configure(MODEL, NUM, CAT)
    SCORER = HybridCVScorer(
        kriteria=KriteriaOwner(),
        model_rf=MODEL,
        fitur_num=NUM,
        fitur_cat=CAT,
    )


def _score_file(path, method):
    """Extract + score one saved CV file. Returns the response dict."""
    if method == "llm":
        import extract_cv_openrouter as llm

        result = llm.extract_file_llm(path)
    else:
        result = rb.extract_file(path)
    row = rb.public_row(result)
    label, proba, score = pc.predict_one_row(MODEL, NUM, CAT, row)
    out = {
        "file": Path(path).name,
        "nama": row.get("nama", ""),
        "email": row.get("email", ""),
        "telepon": row.get("telepon", ""),
        "kota": row.get("kota", ""),
        "lokasi_kategori": row.get("lokasi_kategori", ""),
        "pred_label": label,
        "score": score,
        "p_cocok": round(proba.get("cocok", 0), 3),
        "p_cukup": round(proba.get("cukup", 0), 3),
        "p_kurang": round(proba.get("kurang", 0), 3),
        "features": {k: row.get(k) for k in NUM + CAT},
        "source": result.get("_source", "rule_based"),
        "warnings": result.get("_warnings", []),
    }
    # --- Tambahan untuk frontend (field lama di atas tidak diubah) ---
    # detail: apa yang terbaca dari CV. usage: token dan biaya, hanya ada pada metode llm.
    detail = {
        "kecamatan": row.get("kecamatan", ""),
        "jenjang_pendidikan": row.get("jenjang_pendidikan", ""),
        "status_kuliah": row.get("status_kuliah"),
        "ketersediaan_teks": row.get("ketersediaan_teks", ""),
        "jobs": [
            {
                "line": j.get("line", ""),
                "months": j.get("months"),
                "category": j.get("category"),
                "current": bool(j.get("current")),
                "weak": bool(j.get("weak")),
            }
            for j in (result.get("_jobs") or [])
        ],
    }
    raw = result.get("_llm_raw")
    if raw:
        detail["skills"] = raw.get("skills") or []
    out["detail"] = detail
    if result.get("_usage"):
        out["usage"] = result["_usage"]
    return out


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": "RandomForest",
        "classes": list(MODEL.classes_) if MODEL is not None else [],
        "features_numeric": NUM,
        "features_categorical": CAT,
    }


@app.post("/score")
async def score_one(
    file: UploadFile = File(...),
    method: str = Query("rules", pattern="^(rules|llm)$"),
):
    suffix = Path(file.filename).suffix.lower()
    if suffix not in SUPPORTED:
        return {"file": file.filename, "pred_label": "ERROR",
                "score": None, "error": f"unsupported file type {suffix!r}"}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / file.filename
        with open(path, "wb") as fh:
            shutil.copyfileobj(file.file, fh)
        try:
            return _score_file(path, method)
        except Exception as exc:
            return {"file": file.filename, "pred_label": "ERROR",
                    "score": None, "error": str(exc)}


@app.post("/score-batch")
async def score_batch(
    files: list[UploadFile] = File(...),
    method: str = Query("rules", pattern="^(rules|llm)$"),
):
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for file in files:
            suffix = Path(file.filename).suffix.lower()
            if suffix not in SUPPORTED:
                results.append({"file": file.filename, "pred_label": "ERROR",
                                "score": None, "error": f"unsupported file type {suffix!r}"})
                continue
            path = Path(tmp) / file.filename
            with open(path, "wb") as fh:
                shutil.copyfileobj(file.file, fh)
            try:
                results.append(_score_file(path, method))
            except Exception as exc:
                results.append({"file": file.filename, "pred_label": "ERROR",
                                "score": None, "error": str(exc)})
    scored = [r for r in results if r["pred_label"] != "ERROR"]
    scored.sort(key=lambda r: (r["score"] if r["score"] is not None else -1), reverse=True)
    return {"count": len(results), "scored": len(scored),
            "ranked": scored + [r for r in results if r["pred_label"] == "ERROR"]}


DEMO_PAGE = """
<!doctype html><html><head><meta charset="utf-8"><title>ASAH CV Pipeline</title>
<style>body{font-family:sans-serif;max-width:720px;margin:40px auto;padding:0 16px}
table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:6px;text-align:left}
button{padding:8px 16px;margin-top:8px}</style></head><body>
<h1>ASAH Takoyaki CV Pipeline</h1>
<p>Upload CVs (.pdf, .txt, .docx, .png, .jpg). The API extracts the 15
features and scores them with the Random Forest. Highest score first.</p>
<form id="f"><input type="file" name="files" multiple required>
<select name="method"><option value="rules">rules (free)</option>
<option value="llm">llm (DeepSeek, ~$0.0005/CV)</option></select>
<button>Score CVs</button></form>
<pre id="out"></pre>
<script>document.getElementById('f').onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const method = fd.get('method');
  const files = fd.getAll('files');
  const body = new FormData();
  files.forEach(f => body.append('files', f));
  const r = await fetch('/score-batch?method=' + method, {method: 'POST', body});
  const d = await r.json();
  let html = '<table><tr><th>rank</th><th>score</th><th>label</th><th>name</th><th>file</th></tr>';
  d.ranked.forEach((row, i) => { html += '<tr><td>' + (i+1) + '</td><td>' + row.score +
    '</td><td>' + row.pred_label + '</td><td>' + (row.nama || '') +
    '</td><td>' + row.file + '</td></tr>'; });
  document.getElementById('out').innerHTML = html + '</table>';
};</script></body></html>
"""


@app.get("/", response_class=HTMLResponse)
def demo():
    return DEMO_PAGE
