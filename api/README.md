# ASAH Takoyaki CV Pipeline

Folder of CVs in, ranked list out. Built for the ASAH Week 2-3 work of
team We Cooked (Takoyaki Nusantara), November 2026.

## The pipeline

```
CV (.pdf / .txt / .docx / .png / .jpg)
  -> extract (rules, or LLM) -> 15 features
  -> model_rf_cv.joblib (Random Forest) -> label + score 0-100
  -> ranked.csv, highest score first
```

The LLM only **converts** a CV into facts. It never scores anything.
Scoring is always the Random Forest model your friend built
(`model_rf_cv.joblib`, 300 trees, target `label_rubrik`:
cocok / cukup / kurang). Score = P(cocok) x 100 + P(cukup) x 50.

The 15 features the model needs: `jumlah_pekerjaan`,
`pengalaman_total_bulan`, `pengalaman_fnb_bulan`,
`pengalaman_abu_abu_bulan`, `rata_lama_kerja_bulan`,
`jumlah_pindah_cepat`, `jumlah_pekerjaan_petunjuk_lemah`,
`jumlah_skill_relevan`, `ketersediaan_ada`, `shift_pagi`,
`shift_siang`, `shift_malam`, `bisa_weekend`,
`lokasi_kategori`, `tipe_kerja`. Missing is blank, never 0:
the model imputes numeric missing as -1 and categorical
missing as "tidak_ada" itself, and 0 is a real value.

## Files

| File | What it does |
|---|---|
| `run_pipeline.py` | One command for the whole pipeline (see below) |
| `extract_cv_v2.py` | Rule-based extractor: PDF/TXT/DOCX/image to the 15 features. Free, offline, deterministic. Tested 96.2% field accuracy on 300 dummy CVs |
| `extract_cv_openrouter.py` | LLM extractor: DeepSeek V4 Flash 0731 through OpenRouter, JSON mode. The LLM returns raw facts only (jobs, skills, availability); the code computes the 15 features with the same rules as the rule-based extractor. Falls back to the rule-based extractor if the LLM finds no jobs |
| `predict_cv.py` | Loads `model_rf_cv.joblib` and scores extracted rows |
| `model_rf_cv.joblib` | Your friend's trained model. Do not retrain, just load it |
| `requirements.txt` | Python packages |
| `samples/` | Three test CVs: Harim Dabuk (image-only PDF), Sari Putri (creative PDF), Aruna Miranti (creative PNG) |

## Setup

**Python version: use 3.10, 3.11, 3.12 or 3.13. Do NOT use
Python 3.14.** scikit-learn 1.6.1 has no ready-made install
(a wheel) for 3.14, so pip tries to compile it from source
and the build fails (on Windows it dies in ninja/MSVC with
`metadata-generation-failed`). The model file only loads
under scikit-learn 1.6.1, so a newer scikit-learn is not
a workaround, the Python version has to be 3.13 or older.

On Windows, install 3.12.10, the last 3.12 with a Windows
installer (3.12.11 and newer are security-only releases,
source code only, no installer): python.org/downloads/windows
-> Python 3.12.10, April 8, 2025 -> Download Windows
installer (64-bit). Any 3.13 also works. You can keep
another Python installed alongside it; the `py` launcher
picks the version per project:

```bash
py -3.12 -m venv venv
venv\Scripts\activate        # Windows: venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Linux / Mac the same commands work with `python3.12`
instead of `py -3.12`, and `source venv/bin/activate` to
activate. Check the install with
`python -c "import sklearn; print(sklearn.__version__)"`,
which must print `1.6.1`.

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

**scikit-learn must be 1.6.1.** The model file was saved with
it, and 1.7 and newer cannot load it (`_RemainderColsList`
was removed). `requirements.txt` already pins it.

For image-only / scanned PDFs, the extractor needs OCR.
Pick one:

```bash
pip install rapidocr-onnxruntime
```

or install tesseract on your system (Colab: `!apt install tesseract-ocr`).

For the LLM extractor, set your OpenRouter key. Never paste
it into a file or into chat:

```bash
export OPENROUTER_API_KEY="sk-or-..."
```

### OpenRouter API key (only for `--method llm`)

The key is read from the `OPENROUTER_API_KEY` environment
variable. It is NOT in this zip and never goes in the code.
Get one at openrouter.ai/keys (a key is shown once when you
create it, copy it then). Set it in the same terminal you
run the pipeline or the API from, before running:

```powershell
$env:OPENROUTER_API_KEY="sk-or-..."   # PowerShell
```

```cmd
set OPENROUTER_API_KEY=sk-or-...      # cmd
```

```bash
export OPENROUTER_API_KEY="sk-or-..." # bash / Mac / Linux
```

That lasts for that terminal window only. To set it once
for all terminals on Windows: search "Edit the system
environment variables" -> Environment Variables -> New user
variable `OPENROUTER_API_KEY`, then open a new terminal.
The single LLM script also takes it per command:
`python extract_cv_openrouter.py cv.pdf --api-key sk-or-...`.
The free rule-based extractor (`--method rules`, the
default) needs no key at all.

## Usage

Score a folder of CVs with the free rule-based extractor:

```bash
python run_pipeline.py cvs/ --out ranked.csv
```

Score with the LLM extractor instead (about $0.0005 per CV,
so 50 CVs is about $0.025 and takes a few minutes):

```bash
python run_pipeline.py cvs/ --out ranked.csv --method llm
```

One CV, printed as JSON:

```bash
python run_pipeline.py one_cv.pdf --json
```

The output `ranked.csv` has one row per CV, sorted by score,
with `pred_label`, `score`, `p_cocok`, `p_cukup`, `p_kurang`,
the 15 features, and a `warnings` column. Rows the extractor
could not read are kept at the bottom with `pred_label` ERROR.

The single scripts also work on their own:

```bash
python extract_cv_v2.py cv.pdf --json
python extract_cv_openrouter.py cv.pdf --json
python predict_cv.py --csv extracted.csv --truth cv_dummy_v2.csv --out scored.csv
```

## API (for the frontend)

`api.py` turns the pipeline into a REST API any frontend can
call (React, Streamlit, anything that can POST a file).
The contract is one thing: send a CV file, get back a label
and a score as JSON.

```bash
pip install -r requirements.txt   # includes fastapi + uvicorn
uvicorn api:app --host 0.0.0.0 --port 8000
```

Then:
- `http://localhost:8000` is a demo upload page, no frontend
  needed to test it.
- `http://localhost:8000/docs` is interactive API docs.
- `GET /health` returns `{"status": "ok", ...}` when the
  model is loaded.
- `POST /score?method=rules` with one file in a multipart
  form field called `file` returns one result:
  `{"file": ..., "nama": ..., "pred_label": "cocok",
  "score": 99.5, "p_cocok": 0.99, "p_cukup": 0.01,
  "p_kurang": 0.0, "features": {...15 features...},
  "source": "llm", "warnings": []}`.
- `POST /score-batch?method=rules` with several files in a
  field called `files` returns
  `{"count": 3, "scored": 3, "ranked": [...]}`,
  sorted by score, highest first.
- `?method=llm` uses DeepSeek through OpenRouter instead
  of the rule-based extractor (needs OPENROUTER_API_KEY).
  Scoring is the Random Forest either way.

```bash
curl -F "file=@cv.pdf" "http://localhost:8000/score?method=rules"
curl -F "files=@a.pdf" -F "files=@b.pdf" "http://localhost:8000/score-batch"
```

Tested live 2026-11-30: `/health` ok, `/score` Sari
cocok 99.5, `/score-batch` on the 3 samples ranked
99.5 / 71.0 / 6.0, `/score?method=llm` Sari cocok 99.5.
CORS is open for local development; restrict
`allow_origins` in `api.py` before putting it on a
public server.

- Rule-based extractor: 96.2% of fields right on all 300
  dummy CV rows (6458/6712).
- LLM extractor (DeepSeek V4 Flash 0731): 92.6% of fields
  right on the same 300 rows (6216/6712), cost $0.14 total.
- End to end, both give the same label accuracy: 76.7%
  (230/300) against `label_rubrik`. The labels agree on
  298 of 300 rows. The gap from the notebook's 92.7% is
  mostly the year-only CVs: their exact months are not in
  the text, so months come back blank and the model reads
  that as no experience.
- Real creative CVs: Harim Dabuk scores cukup 71.0,
  Sari Putri cocok 99.5. Aruna Miranti (image-only,
  two-column design) is the weak case: rules give kurang
  6.0, LLM gives cukup 59.7, hand-read truth is cukup
  66.7. OCR mixes the two columns up, so check
  image-only creative CVs by hand.
- With real applicants the most you will get is about
  50 CVs, so the LLM route stays cheap and fast at that
  volume. For the demo, rules first and LLM as the
  fallback for creative CVs is the sensible setup.
