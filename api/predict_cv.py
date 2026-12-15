"""
predict_cv.py -- ASAH Week 3, score extracted CVs with the friend's Random Forest
==================================================================================
Loads model_rf_cv.joblib (RandomForest, 300 trees, 3-class label_rubrik,
saved by the friend's notebook) and scores rows that carry the exact
15 features the model was trained on:

    NUM (13): jumlah_pekerjaan, pengalaman_total_bulan,
      pengalaman_fnb_bulan, pengalaman_abu_abu_bulan,
      rata_lama_kerja_bulan, jumlah_pindah_cepat,
      jumlah_pekerjaan_petunjuk_lemah, jumlah_skill_relevan,
      ketersediaan_ada, shift_pagi, shift_siang, shift_malam,
      bisa_weekend
    CAT (2): lokasi_kategori, tipe_kerja

Score 0-100, exactly as the friend's notebook does it
(BOBOT_SKOR = {"kurang": 0.0, "cukup": 0.5, "cocok": 1.0},
weights looked up by class NAME from model.classes_, never
by position):

    score = P(cocok) * 100 + P(cukup) * 50 + P(kurang) * 0

Missing values are NOT filled here: the model's own Pipeline
imputes numeric missing as -1 and categorical missing as
"tidak_ada". A blank in the input CSV stays blank. Filling a
missing with 0 would be a real value (0 F&B months, 0 quick
moves) and would change the prediction.

sklearn version matters: the .joblib was saved with sklearn
1.6.x (it uses _RemainderColsList, removed in 1.7+). Loading
it with sklearn 1.9 fails, and 1.7 fails too. Run this with
the venv at ~/workspace/ml-venv, which is pinned to
scikit-learn 1.6.1:

    ~/workspace/ml-venv/bin/python predict_cv.py cv.pdf
    ~/workspace/ml-venv/bin/python predict_cv.py --csv extracted_cv_v2.csv --truth cv_dummy_v2.csv --out scored.csv
    ~/workspace/ml-venv/bin/python predict_cv.py --csv extracted_llm.csv --truth cv_dummy_v2.csv --out scored_llm.csv

Usage (single file): extract with extract_cv_v2.py (rule-based)
or extract_cv_openrouter.py (LLM), then predict. --llm uses
the LLM extractor instead of the rule-based one for a single
file (needs the OpenRouter key).
"""

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_cv_v2 as rb  # noqa: E402

DEFAULT_MODEL = Path(__file__).resolve().parent / "model_rf_cv.joblib"
BOBOT_SKOR = {"kurang": 0.0, "cukup": 0.5, "cocok": 1.0}


def load_model(path=DEFAULT_MODEL):
    bundle = joblib.load(path)
    return bundle["model"], bundle["num"], bundle["cat"]


def predict(model, num, cat, df):
    """df has the 15 feature columns (blanks = missing). Returns
    (labels, proba DataFrame with one column per class, scores)."""
    X = df[num + cat].copy()
    for c in num:
        X[c] = pd.to_numeric(X[c], errors="coerce")
    for c in cat:
        X[c] = X[c].replace("", np.nan)
    labels = model.predict(X)
    proba = model.predict_proba(X)
    classes = list(model.classes_)
    proba_df = pd.DataFrame(proba, columns=classes, index=df.index)
    w = np.array([BOBOT_SKOR[c] for c in classes])
    scores = (proba @ w * 100).round(1)
    return labels, proba_df, scores


def predict_one_row(model, num, cat, row):
    labels, proba_df, scores = predict(model, num, cat, pd.DataFrame([row]))
    return labels[0], proba_df.iloc[0].to_dict(), float(scores[0])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", nargs="?", help="Single CV file (.pdf/.txt/.docx/.png/.jpg)")
    ap.add_argument("--model", default=str(DEFAULT_MODEL), help="Path to model_rf_cv.joblib")
    ap.add_argument("--csv", help="CSV of extracted features (one row per CV)")
    ap.add_argument("--truth", help="Ground-truth CSV (cv_dummy_v2.csv) to compare labels against")
    ap.add_argument("--out", help="CSV to write with label + score added")
    ap.add_argument("--llm", action="store_true",
                    help="Use the LLM extractor for a single file (needs OpenRouter key)")
    ap.add_argument("--json", action="store_true", help="Print a single-file result as JSON")
    args = ap.parse_args()

    model, num, cat = load_model(args.model)
    print(f"model: {type(model.steps[-1][1]).__name__} "
          f"({model.steps[-1][1].n_estimators} trees), "
          f"classes {list(model.classes_)}, features {len(num)} numeric + {len(cat)} categorical",
          file=sys.stderr)

    if args.csv:
        df = pd.read_csv(args.csv, dtype=str, keep_default_na=False)
        labels, proba_df, scores = predict(model, num, cat, df)
        out = df.copy()
        out["pred_label"] = labels
        out["score"] = scores
        for c in model.classes_:
            out[f"p_{c}"] = proba_df[c].round(3).values
        if args.out:
            out.to_csv(args.out, index=False)
            print(f"Wrote {args.out} ({len(out)} rows)")
        if args.truth:
            truth = pd.read_csv(args.truth, dtype=str, keep_default_na=False)
            truth = truth.set_index("cv_id")
            common = [i for i in out["cv_id"] if i in truth.index] if "cv_id" in out.columns else []
            if common:
                y_true = truth.loc[common, "label_rubrik"]
                y_pred = out.set_index("cv_id").loc[common, "pred_label"]
                acc = (y_true.values == y_pred.values).mean()
                print(f"\nAccuracy vs label_rubrik on {len(common)} rows: {acc:.3f} "
                      f"({(y_true.values == y_pred.values).sum()}/{len(common)})")
                print("Notebook (ground-truth features, 5-fold CV): 0.927 accuracy.")
                print("This run uses EXTRACTED features, so it is lower where")
                print("extraction differs from ground truth (e.g. year-only rows).")
                print("\nConfusion (rows = truth, cols = predicted):")
                print(pd.crosstab(y_true, y_pred,
                                  rownames=["truth"], colnames=["pred"]).to_string())
                print(f"\nMean score by predicted label:")
                print(out.set_index("cv_id").loc[common].groupby("pred_label")["score"]
                      .agg(["mean", "count"]).round(1).to_string())
            else:
                print("No matching cv_id between --csv and --truth; skipped accuracy.")
        else:
            print(out[["cv_id", "pred_label", "score"]].to_string(index=False)
                  if "cv_id" in out.columns else out[["pred_label", "score"]].to_string(index=False))
        return 0

    if not args.file:
        ap.print_help()
        return 0
    if args.llm:
        import extract_cv_openrouter as llm

        result = llm.extract_file_llm(args.file)
    else:
        result = rb.extract_file(args.file)
    row = rb.public_row(result)
    label, proba, score = predict_one_row(model, num, cat, row)
    if args.json:
        print(json.dumps({
            "file": args.file, "source": result.get("_source", "rule_based"),
            "pred_label": label, "score": score, "proba": proba,
            "features": {k: row.get(k) for k in num + cat},
            "warnings": result.get("_warnings", []),
        }, ensure_ascii=False, indent=2))
    else:
        print(f"file: {args.file} (source: {result.get('_source', 'rule_based')})")
        print(f"  predicted label: {label}")
        print(f"  score: {score} / 100   (P(cocok)={proba.get('cocok', 0):.3f}, "
              f"P(cukup)={proba.get('cukup', 0):.3f}, P(kurang)={proba.get('kurang', 0):.3f})")
        print("  features:")
        for k in num + cat:
            print(f"    {k}: {row.get(k)}")
        if result.get("_warnings"):
            print("  warnings:")
            for w in result["_warnings"]:
                print(f"    - {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
