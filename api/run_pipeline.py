"""
run_pipeline.py -- ASAH Takoyaki CV pipeline, one command
===========================================================
Folder of CVs in, ranked list out.

    python run_pipeline.py cvs/ --out ranked.csv
    python run_pipeline.py cvs/ --out ranked.csv --method llm
    python run_pipeline.py cvs/ --out ranked.csv --method llm --workers 8
    python run_pipeline.py one_cv.pdf --json

What happens for each CV:
  1. Extract: --method rules (default) uses extract_cv_v2.py,
     free, offline, deterministic. --method llm uses
     extract_cv_openrouter.py, DeepSeek V4 Flash 0731 through
     OpenRouter, about $0.0005 per CV. The LLM only converts
     the CV into raw facts; the code computes the 15 features.
  2. Score: predict_cv.py loads model_rf_cv.joblib (your
     friend's Random Forest) and predicts a label
     (cocok / cukup / kurang) and a score 0-100, where
     score = P(cocok)*100 + P(cukup)*50.
  3. Rank: the output CSV is sorted by score, highest first.

Setup first (see README.md): Python 3.10+, pip install -r
requirements.txt, scikit-learn MUST be 1.6.1 (the .joblib
was saved with it; 1.7+ cannot load it). For --method llm,
set the OPENROUTER_API_KEY environment variable. For
image-only / scanned PDFs, install tesseract or
rapidocr-onnxruntime so OCR can read them.
"""

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_cv_v2 as rb
import predict_cv as pc

SUPPORTED = {".pdf", ".txt", ".docx", ".png", ".jpg", ".jpeg"}


def _process_one(f, args, model, num, cat, llm):
    """Extract + score one CV file. Returns (row, cost, fell_back)."""
    try:
        if args.method == "llm":
            result = llm.extract_file_llm(f, api_key=args.api_key, tag=f.name)
        else:
            result = rb.extract_file(f)
    except Exception as exc:
        print(f"  {f.name}: SKIP ({exc})", file=sys.stderr)
        return {"file": f.name, "nama": "", "pred_label": "ERROR",
                "score": "", "error": str(exc)}, 0.0, False
    row = rb.public_row(result)
    try:
        label, proba, score = pc.predict_one_row(model, num, cat, row)
    except Exception as exc:
        print(f"  {f.name}: scoring failed ({exc})", file=sys.stderr)
        return {"file": f.name, "nama": row.get("nama", ""), "pred_label": "ERROR",
                "score": "", "error": str(exc)}, 0.0, False
    source = result.get("_source", "rule_based")
    cost = (result.get("_usage") or {}).get("cost_usd") or 0.0
    fell_back = source == "rule_based_fallback"
    if args.method == "llm":
        print(f"  {f.name}: {label} {score} [{source} ${cost:.4f}]", file=sys.stderr)
    else:
        print(f"  {f.name}: {label} {score} [{source}]", file=sys.stderr)
    return {
        "file": f.name,
        "nama": row.get("nama", ""),
        "email": row.get("email", ""),
        "telepon": row.get("telepon", ""),
        "kota": row.get("kota", ""),
        "lokasi_kategori": row.get("lokasi_kategori", ""),
        "jumlah_pekerjaan": row.get("jumlah_pekerjaan", ""),
        "pengalaman_total_bulan": row.get("pengalaman_total_bulan", ""),
        "pengalaman_fnb_bulan": row.get("pengalaman_fnb_bulan", ""),
        "jumlah_skill_relevan": row.get("jumlah_skill_relevan", ""),
        "ketersediaan_ada": row.get("ketersediaan_ada", ""),
        "pred_label": label,
        "score": score,
        "p_cocok": round(proba.get("cocok", 0), 3),
        "p_cukup": round(proba.get("cukup", 0), 3),
        "p_kurang": round(proba.get("kurang", 0), 3),
        "source": source,
        "warnings": "; ".join(result.get("_warnings", [])),
    }, cost, fell_back


def _run_all(files, args, model, num, cat, llm):
    """Run every file, in parallel when --method llm and --workers > 1.
    Returns (rows, total_cost, fallbacks). Rows come back in file
    order; the ranked output is sorted by score afterwards."""
    use_pool = args.method == "llm" and args.workers and args.workers > 1 and len(files) > 1
    if use_pool:
        print(f"workers: {args.workers} parallel LLM calls", file=sys.stderr)
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            results = list(ex.map(
                lambda f: _process_one(f, args, model, num, cat, llm), files))
    else:
        results = [_process_one(f, args, model, num, cat, llm) for f in files]
    rows = [r for r, _c, _fb in results]
    total_cost = sum(c for _r, c, _fb in results)
    fallbacks = sum(1 for _r, _c, fb in results if fb)
    return rows, total_cost, fallbacks


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="A CV file, or a folder of CV files")
    ap.add_argument("--out", default="ranked.csv", help="Ranked CSV to write (default ranked.csv)")
    ap.add_argument("--method", choices=["rules", "llm"], default="rules",
                    help="rules = free offline extractor (default); llm = DeepSeek via OpenRouter (~$0.0005/CV)")
    ap.add_argument("--model", default=None, help="Path to model_rf_cv.joblib (default: next to this script)")
    ap.add_argument("--api-key", default=None,
                    help="OpenRouter API key for --method llm (env var OPENROUTER_API_KEY preferred; "
                         "a key on the command line stays in your shell history)")
    ap.add_argument("--workers", type=int, default=4,
                    help="Parallel LLM calls for a folder run (default 4; 1 = one at a time. "
                         "Only used with --method llm. Higher is faster until OpenRouter "
                         "rate-limits you, then the 429 backoff kicks in.)")
    ap.add_argument("--json", action="store_true", help="Print one CV's result as JSON (single file only)")
    args = ap.parse_args()

    model, num, cat = pc.load_model(args.model or pc.DEFAULT_MODEL)
    print(f"model: RandomForest, classes {list(model.classes_)}, "
          f"method: {args.method}", file=sys.stderr)

    path = Path(args.input)
    files = [path] if path.is_file() else sorted(
        p for p in path.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED
    )
    if not files:
        print(f"error: no CV files found in {args.input}", file=sys.stderr)
        return 1

    if args.method == "llm":
        import extract_cv_openrouter as llm

    t0 = time.time()
    rows, total_cost, fallbacks = _run_all(files, args, model, num, cat, llm if args.method == "llm" else None)

    scored = [r for r in rows if r["pred_label"] != "ERROR"]
    scored.sort(key=lambda r: (r["score"] if r["score"] != "" else -1), reverse=True)
    ranked = scored + [r for r in rows if r["pred_label"] == "ERROR"]
    fields = ["file", "nama", "email", "telepon", "kota", "lokasi_kategori",
              "jumlah_pekerjaan", "pengalaman_total_bulan", "pengalaman_fnb_bulan",
              "jumlah_skill_relevan", "ketersediaan_ada", "pred_label", "score",
              "p_cocok", "p_cukup", "p_kurang", "source", "warnings", "error"]
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(ranked)
    print(f"\nWrote {args.out} ({len(ranked)} CVs, {len(scored)} scored, "
          f"{len(rows) - len(scored)} errors)", file=sys.stderr)
    if args.method == "llm":
        print(f"LLM: ${total_cost:.4f} total for {len(scored)} CVs, "
              f"{fallbacks} fell back to rules, {time.time() - t0:.0f}s", file=sys.stderr)
    else:
        print(f"took {time.time() - t0:.0f}s", file=sys.stderr)
    print(f"{'rank':>4}  {'score':>5}  {'label':<6}  name", file=sys.stderr)
    for i, r in enumerate(scored, 1):
        print(f"{i:>4}  {r['score']:>5}  {r['pred_label']:<6}  {r['nama']} ({r['file']})", file=sys.stderr)
    if args.json and len(files) == 1 and scored:
        print(json.dumps(scored[0], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
