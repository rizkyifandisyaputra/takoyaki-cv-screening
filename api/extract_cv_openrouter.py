"""
extract_cv_openrouter.py -- ASAH Week 3, LLM extraction into the Random Forest features
========================================================================================
Pipeline agreed with Ari on 2026-11-30:

    PDF / TXT / DOCX --(pdftotext or OCR, from extract_cv_v2.py)--> text
    text --(OpenRouter, DeepSeek, JSON mode)--> RAW facts only
    raw facts --(this script, deterministic code)--> the exact 15 Random Forest features
    15 features --(friend's model_rf_cv.joblib, not in the workspace yet)--> label + score

The LLM does NOT do the counting. It returns jobs (title, employer,
start, end, task bullets), skills (exact phrases), availability
(exact text, shifts, weekend) and location as written. This script
then computes, with the same rules as the rule-based extractor
(extract_cv_v2.py, tested 96.2% on the 300 dummy rows):

  months = end - start, Present / Sekarang = Nov 2026, year-only
  dates -> months None (never a guessed number); pindah_cepat =
  an ended job under 6 months; petunjuk_lemah = generic title +
  generic employer; jumlah_skill_relevan counts only the 8
  relevant skills, each once; lokasi_kategori comes from
  kecamatan (area_cabang / sekitar / jauh), not kota alone;
  rata_lama_kerja_bulan = total months / job count, None if no
  jobs or any job is year-only.

Missing is null, never 0: the friend's model imputes numeric
missing as -1 and categorical missing as "tidak_ada" itself, and
0 is a real value (e.g. 0 F&B months, 0 quick moves).

Usage:
    python3 extract_cv_openrouter.py cv.pdf --json
    python3 extract_cv_openrouter.py cv.pdf --json --model deepseek/deepseek-chat
    python3 extract_cv_openrouter.py --csv cv_dummy_v2.csv --out extracted_llm.csv --limit 10
    python3 extract_cv_openrouter.py --text "teks_cv..." --json

Auth: the OpenRouter key lives in the Muse secure connection
`custom.openrouter` (never in this file). The script first tries
that surrogate, then falls back to the OPENROUTER_API_KEY
environment variable, then to --api-key (for Colab / local use
only, do not paste a key in chat).

Default model: deepseek/deepseek-v4-flash-0731 on OpenRouter.
OpenRouter rates checked 2026-11-30: $0.0456 / 1M input tokens,
$0.27 / 1M output tokens, which looks way cheaper than v3.1. In
practice it is NOT: Flash burns about 1000-1500 hidden reasoning
tokens per call, billed as output, so a real CV costs $0.0003
to $0.0005, about the same as v3.1 ($0.00057). Reasoning controls
tried 2026-11-30 (effort low, max_tokens 128) did not reduce
the reasoning tokens. The script prints the tokens actually
used and the cost OpenRouter reports (usage.cost when present),
otherwise the estimate at those rates, so the real spend is
visible on every run.

If the LLM call fails, returns blank / invalid JSON after a
retry, or finds 0 jobs when the rule-based extractor finds
some, this script falls back to the rule-based extractor and
marks the row _source = "rule_based_fallback". The tested
96.2% rule-based result is the floor, not something the LLM
is allowed to drag down silently.

Step log (printed to stderr, always on, so you can see the
key is actually used):
  step 0: which key source was found (secure connection /
          env var OPENROUTER_API_KEY / --api-key). The key
          itself is never printed.
  step 1: text extracted from the file, in characters.
  step 2: POST to OpenRouter, model + call number.
  step 3: HTTP 200 + tokens used (prompt / completion).
  step 4: JSON parsed, jobs + skills counted.
  step 5: features computed, source + cost for this CV.
  FAILED: the step that failed and why, then the fallback
          to the rule-based extractor (source =
          rule_based_fallback). The cost shown is everything
          the CV burned, retries included.
If you see [llm $0.0005] in run_pipeline.py, the LLM ran.
If you see [rule_based_fallback $0.0000], the call failed
and the rules did the CV instead. Set LLM_VERBOSE=0 to
turn the step log off.

max_tokens is 4000, not 2000: Flash burns ~1000-2000 hidden
reasoning tokens per call, billed as output. With 2000 the
model often hits the cap mid-reasoning and returns blank
content (completion=2000, 0 chars of JSON) or a truncated
JSON. 4000 leaves room for the reasoning AND the JSON; the
model stops after the JSON object, so the extra headroom
does not add tokens to a good call.
"""

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_cv_v2 as rb  # noqa: E402  (reuse: text reading, job rules, skill lists)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "deepseek/deepseek-v4-flash-0731"
# OpenRouter rates for deepseek-v4-flash-0731, checked 2026-11-30
# from the OpenRouter models API: $0.0456 / 1M input tokens,
# $0.27 / 1M output tokens. Used ONLY for the printed estimate;
# usage.cost from OpenRouter wins.
PRICE_IN_PER_1M = 0.0456
PRICE_OUT_PER_1M = 0.27
REFERENCE_YEAR, REFERENCE_MONTH = 2026, 11

# Step log: prints one line per LLM step to stderr so the
# caller can see the key was used and where a call failed.
# On by default; set LLM_VERBOSE=0 to turn it off.
VERBOSE = os.environ.get("LLM_VERBOSE", "1") != "0"


def _log(msg, tag=None):
    if VERBOSE:
        prefix = f"[LLM] [{tag}] " if tag else "[LLM] "
        print(f"{prefix}{msg}", file=sys.stderr, flush=True)

SYSTEM_PROMPT = (
    "You extract raw facts from an Indonesian CV and return JSON only. "
    "Do NOT calculate months, totals, averages or scores. Do NOT guess "
    "a value that is not in the text: use null. Copy names, phrases and "
    "dates exactly as written. Return a JSON object with exactly these keys:\n"
    '{"nama": string or null, "email": string or null, "telepon": string or null, '
    '"kota": string or null, "kecamatan": string or null, '
    '"jenjang_pendidikan": "SMA_SMK" or "S1" or "D3" or "SMP" or null, '
    '"status_kuliah": 1 or 0 or null, '
    '"jobs": [{"title": string, "employer": string or null, '
    '"start": "YYYY-MM" or "YYYY" or null, "end": "YYYY-MM" or "YYYY" or "present" or null, '
    '"tasks": [string, ...]}], '
    '"skills": [exact skill phrases as written in the CV, ...], '
    '"ketersediaan_teks": string or null, '
    '"tipe_kerja": "full_time" or "part_time" or null, '
    '"shift_pagi": 1 or 0 or null, "shift_siang": 1 or 0 or null, '
    '"shift_malam": 1 or 0 or null, "bisa_weekend": 1 or 0 or null}\n'
    'Dates: "Jan 2024" -> "2024-01", "Maret 2023" -> "2023-03", '
    '"12/2024" -> "2024-12", "Sekarang" / "Present" -> "present", '
    'a bare year "2024" -> "2024" (do not invent a month). '
    'A job with no dates gets start and end null. '
    'Job dates come ONLY from the work experience section '
    '(Pengalaman Kerja / Experience / Riwayat Pekerjaan). Never '
    'use the education dates (Pendidikan) as job dates. '
    'ketersediaan_teks comes ONLY from the availability section '
    '(Ketersediaan / Availability). If there is no such section, '
    'it is null, even if the CV photo or decoration contains '
    'words like OPEN. '
    'skills: list every skill phrase in the CV, exactly as written, '
    'even if it is not obviously relevant. ketersediaan_teks: the '
    'availability section exactly as written, or null if there is '
    'no availability section. shift_*: 1 if that shift is stated, '
    '0 if availability is stated but that shift is not, null if '
    'there is no availability section. bisa_weekend: same rule. '
    'Return JSON only, no other text.'
)


def _auth_headers():
    """Return (Authorization headers, key source) from the secure
    connection, else the env var. Source is only a label, never
    the key itself."""
    try:
        sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
        from dynamic_credentials import add_surrogate_to_request

        req = urllib.request.Request(OPENROUTER_URL)
        add_surrogate_to_request(req, "custom.openrouter", allowed_hosts=["openrouter.ai"])
        headers = dict(req.header_items())
        if "Authorization" in headers:
            return headers, "secure connection (custom.openrouter)"
    except Exception:
        pass
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if key:
        return {"Authorization": f"Bearer {key}"}, "env var OPENROUTER_API_KEY"
    return {}, "none"


def _key_source(api_key=None):
    """Where the key would come from, without using it. Only a
    label, never the key itself."""
    if api_key:
        return "--api-key"
    _auth, source = _auth_headers()
    return source


def call_llm(text, model, api_key=None, timeout=120, tag=None):
    """Call OpenRouter chat completions in JSON mode. Returns (raw, usage).

    Retries once on a blank / unparseable reply, and up to 3 times
    on HTTP 429 (rate limited), waiting out the Retry-After header
    when the provider sends one. Raises RuntimeError with the
    provider's message on other HTTP errors (401 = bad key,
    402 = out of credits).
    """
    headers = {"Content-Type": "application/json", "X-Title": "ASAH CV extractor"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        auth, _key_source = _auth_headers()
        headers.update(auth)
    if "Authorization" not in headers:
        raise RuntimeError(
            "no OpenRouter API key: connect it in Muse (custom.openrouter), "
            "or set OPENROUTER_API_KEY, or pass --api-key"
        )
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Extract the raw facts from this CV as JSON:\n\n" + text},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0,
        # 4000, not 2000: Flash burns ~1000-2000 hidden reasoning
        # tokens per call, billed as output. With max_tokens 2000
        # the model often hits the cap mid-reasoning and returns
        # blank content (completion=2000, 0 chars of JSON) or a
        # truncated JSON. 4000 leaves room for the reasoning AND
        # the JSON; the model stops after the JSON object, so the
        # extra headroom does not add tokens to a good call.
        "max_tokens": 8000,
        "reasoning": {"enabled": False},
    }
    last_error = None
    blank_retries = 0
    rate_retries = 0
    call_no = 0
    # Usage summed across every HTTP 200 in this call, including
    # retries, so a failed call still reports what it burned.
    usage_sum = {"prompt_tokens": 0, "completion_tokens": 0}
    while True:
        call_no += 1
        _log(f"step 2: POST {OPENROUTER_URL} model={model} call={call_no}", tag)
        req = urllib.request.Request(
            OPENROUTER_URL, data=json.dumps(body).encode(), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and rate_retries < 3:
                rate_retries += 1
                try:
                    wait = float(exc.headers.get("Retry-After"))
                except (TypeError, ValueError):
                    wait = 10.0 * rate_retries
                wait = min(wait, 60.0)
                _log(f"step 2: rate limited (429), waiting {wait:.0f}s "
                     f"before retry {rate_retries}/3", tag)
                time.sleep(wait)
                continue
            detail = exc.read().decode("utf-8", "replace")[:500]
            _log(f"step 2 FAILED: OpenRouter HTTP {exc.code}: {detail[:200]}", tag)
            raise RuntimeError(f"OpenRouter HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            _log(f"step 2 FAILED: request failed: {exc}", tag)
            raise RuntimeError(f"OpenRouter request failed: {exc}") from exc
        content = ""
        try:
            content = payload["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            content = ""
        usage = payload.get("usage") or {}
        usage_sum["prompt_tokens"] += usage.get("prompt_tokens") or 0
        usage_sum["completion_tokens"] += usage.get("completion_tokens") or 0
        if usage.get("cost") is not None:
            usage_sum["cost"] = usage_sum.get("cost", 0.0) + float(usage["cost"])
        _log(f"step 3: HTTP 200, prompt={usage.get('prompt_tokens')} "
             f"completion={usage.get('completion_tokens')} tokens, "
             f"{len(content)} chars of JSON", tag)
        if content.strip():
            return content, usage_sum
        blank_retries += 1
        last_error = "blank content (DeepSeek/OpenRouter returned only spaces, retrying)"
        _log(f"step 3 FAILED: {last_error}", tag)
        if blank_retries >= 2:
            break
    _log(f"step 3 FAILED: LLM returned no usable JSON after 2 attempts: {last_error}", tag)
    err = RuntimeError(f"LLM returned no usable JSON after 2 attempts: {last_error}")
    err.usage = usage_sum  # what the failed calls burned, for honest costing
    raise err


def _parse_llm_date(value):
    """'2024-01' -> ((2024,1), True, False); '2024' -> ((2024,None), False, False);
    'present' -> ((2026,11), True, True). Returns (date, has_months, is_current)."""
    if value is None:
        return None, False, False
    s = str(value).strip().lower()
    if s in ("present", "sekarang", "now"):
        return (REFERENCE_YEAR, REFERENCE_MONTH), True, True
    m = re.fullmatch(r"(\d{4})-(\d{2})", s)
    if m:
        return (int(m.group(1)), int(m.group(2))), True, False
    m = re.fullmatch(r"(\d{2})/(\d{4})", s)
    if m:
        return (int(m.group(2)), int(m.group(1))), True, False
    if re.fullmatch(r"\d{4}", s):
        return (int(s), None), False, False
    return None, False, False


def _norm_jenjang(value):
    if not value:
        return ""
    s = str(value).strip().lower()
    if s in ("s1", "sarjana", "magister", "s-1"):
        return "S1"
    if s in ("d3", "diploma", "d-3"):
        return "D3"
    if s in ("sma_smk", "sma/smk", "sma", "smk"):
        return "SMA_SMK"
    if s == "smp":
        return "SMP"
    return ""


def compute_features(raw, text):
    """Deterministic computation of the 15 RF features from LLM raw facts.

    Uses the same rules as extract_cv_v2.extract: classify_job,
    is_weak_job, months_between, the 8 relevant skills, the
    kecamatan -> lokasi_kategori map. Nothing here is guessed by
    the LLM; the LLM only supplied the raw facts.
    """
    warnings = []
    low = rb.normalise(text)

    nama = (raw.get("nama") or "").strip()
    if nama and rb.normalise(nama) not in low:
        warnings.append(f"nama {nama!r} not found in the CV text; kept as returned.")
    email = (raw.get("email") or "").strip().lower()
    if email and email not in low:
        warnings.append(f"email {email!r} not found in the CV text; dropped.")
        email = ""
    telepon = re.sub(r"\D", "", str(raw.get("telepon") or ""))
    if telepon.startswith("62"):
        telepon = "0" + telepon[2:]
    text_digits = re.sub(r"\D", "", text)
    if telepon and telepon not in text_digits and ("62" + telepon[1:]) not in text_digits:
        warnings.append(f"telepon {telepon!r} digits not found in the CV text; dropped.")
        telepon = ""

    kecamatan = (raw.get("kecamatan") or "").strip()
    if kecamatan and kecamatan not in rb.KECAMATAN_TO_KOTA:
        # LLM may return a kecamatan outside the v2 map; keep it
        # as written, it just does not map to a known kota.
        pass
    kota = (raw.get("kota") or "").strip()
    if not kota:
        kota = rb.KECAMATAN_TO_KOTA.get(kecamatan, "")
    if kecamatan in rb.AREA_KECAMATAN:
        lokasi = "area_cabang"
    elif kecamatan in rb.SEKITAR_KECAMATAN:
        lokasi = "sekitar"
    elif kota in ("Bogor", "Depok"):
        lokasi = "area_cabang"
    elif kota:
        lokasi = "jauh"
    else:
        lokasi = ""

    jenjang = _norm_jenjang(raw.get("jenjang_pendidikan"))
    status_kuliah = raw.get("status_kuliah")
    status_kuliah = 1 if status_kuliah == 1 else 0

    # ---- jobs: months and categories computed here, not by the LLM ----
    jobs = []
    for j in raw.get("jobs") or []:
        title = (j.get("title") or "").strip()
        employer = (j.get("employer") or "").strip()
        if not title and not employer:
            continue
        start, start_months, _ = _parse_llm_date(j.get("start"))
        end, end_months, is_current = _parse_llm_date(j.get("end"))
        has_months = bool(start_months and end_months)
        months = rb.months_between(start, end) if (has_months and start and end) else None
        line = title
        if employer:
            line = f"{title} - {employer}"
        if start or end:
            line += f" ({j.get('start') or ''} - {j.get('end') or ''})"
        job = {
            "line": line, "start": start, "end": end, "current": is_current,
            "has_months": has_months, "tasks": list(j.get("tasks") or []),
            "months": months,
        }
        job["category"] = rb.classify_job(job)
        job["weak"] = rb.is_weak_job(job)
        jobs.append(job)

    n_jobs = len(jobs)
    unknown_months = any(j["months"] is None for j in jobs)
    if unknown_months:
        warnings.append(
            "tahun_saja: at least one job has year-only dates, so exact "
            "months are not in the text; pengalaman_*_bulan is None, "
            "not a guessed number."
        )
    if n_jobs:
        total = sum(j["months"] for j in jobs) if not unknown_months else None
        fnb = sum(j["months"] for j in jobs if j["category"] == "fnb") if not unknown_months else None
        abu = sum(j["months"] for j in jobs if j["category"] == "abu") if not unknown_months else None
    else:
        total, fnb, abu = 0, 0, 0
    rata = (total / n_jobs) if (total is not None and n_jobs) else None
    cepat = sum(1 for j in jobs if (not j["current"]) and j["months"] is not None and j["months"] < 6)
    weak = sum(1 for j in jobs if j["weak"])
    if any(j["weak"] and not j["tasks"] for j in jobs):
        warnings.append(
            "generic title at a generic employer with no task bullet: "
            "F&B vs other is a guess (majority class), low confidence."
        )

    # ---- skills: only phrases actually in the text count ----
    found_relevant = set()
    for s in raw.get("skills") or []:
        s_norm = rb.normalise(str(s).strip())
        if not s_norm:
            continue
        if s_norm not in low and s_norm.replace(" ", "") not in low.replace(" ", ""):
            warnings.append(f"skill {str(s)!r} not found in the CV text; ignored.")
            continue
        if s_norm in rb.RELEVANT_SKILLS:
            found_relevant.add(s_norm)
            continue
        for syn, target in rb.SKILL_SYNONYMS.items():
            if syn in s_norm:
                found_relevant.add(target)
                break
    n_relevant = len(found_relevant)

    # ---- availability ----
    ket_teks = (raw.get("ketersediaan_teks") or "").strip()
    if not ket_teks:
        ketersediaan_ada = 0
        tipe_kerja, shift_pagi, shift_siang, shift_malam, bisa_weekend = "", None, None, None, None
    else:
        ketersediaan_ada = 1
        ket_teks = " ".join(ket_teks.split())
        tipe = (raw.get("tipe_kerja") or "").strip().lower()
        tipe_kerja = tipe if tipe in ("full_time", "part_time") else ""
        def _shift(key):
            v = raw.get(key)
            return 1 if v == 1 else 0
        shift_pagi, shift_siang, shift_malam = _shift("shift_pagi"), _shift("shift_siang"), _shift("shift_malam")
        bw = raw.get("bisa_weekend")
        bisa_weekend = 1 if bw == 1 else (0 if bw == 0 else None)

    # Date format, from the raw text (the LLM normalises dates away).
    if re.search(r"\d{2}/\d{4}", text):
        fmt = "mm/yyyy"
    elif re.search(rf"{rb.MONTH_RE}\s+\d{{4}}", text, re.I):
        fmt = "bulan_tahun"
    elif re.search(r"\b\d{4}\s*-\s*(\d{4}|sekarang)", text, re.I):
        fmt = "tahun_saja"
    else:
        fmt = ""

    pengalaman_fb = bool(fnb) if fnb is not None else False
    bersedia_shift = bool(
        ketersediaan_ada == 1
        and (shift_pagi or shift_siang or shift_malam)
        and bisa_weekend == 1
    )
    domisili = lokasi == "area_cabang"

    return {
        "nama": nama, "email": email, "telepon": telepon, "kota": kota,
        "kecamatan": kecamatan, "lokasi_kategori": lokasi,
        "jenjang_pendidikan": jenjang, "status_kuliah": status_kuliah,
        "jumlah_pekerjaan": n_jobs,
        "pengalaman_total_bulan": total,
        "pengalaman_fnb_bulan": fnb,
        "pengalaman_abu_abu_bulan": abu,
        "rata_lama_kerja_bulan": rata,
        "jumlah_pindah_cepat": cepat,
        "jumlah_pekerjaan_petunjuk_lemah": weak,
        "jumlah_skill_relevan": n_relevant,
        "ketersediaan_ada": ketersediaan_ada,
        "tipe_kerja": tipe_kerja,
        "shift_pagi": shift_pagi, "shift_siang": shift_siang,
        "shift_malam": shift_malam, "bisa_weekend": bisa_weekend,
        "ketersediaan_teks": ket_teks, "format_tanggal": fmt,
        "pengalaman_fb": pengalaman_fb, "bersedia_shift": bersedia_shift,
        "domisili": domisili,
        "_jobs": jobs, "_warnings": warnings,
    }


def extract_text_llm(text, model=DEFAULT_MODEL, api_key=None, tag=None):
    """Full pipeline for one CV text. Returns (result, usage, cost_usd).

    If the LLM call fails or returns invalid JSON after a retry,
    fall back to the rule-based extractor and mark the row
    _source = "rule_based_fallback". The tested rule-based
    result is the floor; a bad LLM reply must never produce
    a wrong row or an empty one.
    """
    last_usage, last_error = {}, None
    source = _key_source(api_key)
    if source == "none":
        _log("step 0 FAILED: no OpenRouter API key found anywhere", tag)
    else:
        _log(f"step 0: API key found via {source}", tag)
    _log(f"step 1: CV text ready, {len(text)} chars, model={model}", tag)
    # Tokens/cost summed across every attempt, including failed
    # ones, so the row reports what was really spent.
    tot_in = tot_out = 0
    tot_cost = None

    def _add_usage(usage):
        nonlocal tot_in, tot_out, tot_cost
        usage = usage or {}
        tot_in += usage.get("prompt_tokens") or 0
        tot_out += usage.get("completion_tokens") or 0
        if usage.get("cost") is not None:
            tot_cost = (tot_cost or 0.0) + float(usage["cost"])

    def _total_cost():
        if tot_cost is not None:
            return tot_cost, False
        return (tot_in / 1_000_000 * PRICE_IN_PER_1M
                + tot_out / 1_000_000 * PRICE_OUT_PER_1M), True

    for attempt in range(2):
        try:
            content, usage = call_llm(text, model, api_key=api_key, tag=tag)
            _add_usage(usage)
            last_usage = usage
            raw = json.loads(content)
            if not isinstance(raw, dict):
                raise ValueError(f"LLM returned JSON that is not an object: {content[:300]!r}")
            _log(f"step 4: JSON parsed, {len(raw.get('jobs') or [])} jobs, "
                 f"{len(raw.get('skills') or [])} skills", tag)
            break
        except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
            _add_usage(getattr(exc, "usage", {}))
            last_error = exc
            _log(f"step 4 FAILED (attempt {attempt + 1}/2): {exc}", tag)
            raw = None
    if raw is None:
        cost, cost_estimated = _total_cost()
        _log(f"FAILED: LLM call failed ({last_error}); falling back to rule-based extractor", tag)
        rb_result = rb.extract(text)
        rb_result["_source"] = "rule_based_fallback"
        rb_result["_warnings"] = (rb_result.get("_warnings") or []) + [
            f"LLM failed ({last_error}); fell back to the rule-based extractor."
        ]
        rb_result["_usage"] = {"model": model, "prompt_tokens": tot_in,
                               "completion_tokens": tot_out,
                               "cost_usd": round(float(cost), 6),
                               "cost_estimated": cost_estimated}
        rb_result["_llm_raw"] = None
        return rb_result, last_usage, cost
    result = compute_features(raw, text)
    result["_llm_raw"] = raw
    result["_source"] = "llm"
    cost, cost_estimated = _total_cost()
    result["_usage"] = {
        "model": model, "prompt_tokens": tot_in, "completion_tokens": tot_out,
        "cost_usd": round(float(cost), 6), "cost_estimated": cost_estimated,
    }
    _log(f"step 5: features computed -> source=llm, "
         f"jobs={result['jumlah_pekerjaan']} total_months={result['pengalaman_total_bulan']} "
         f"cost=${cost:.4f}{' (estimated)' if cost_estimated else ''}", tag)
    # Fallback: LLM found no jobs but the rules do. Keep the floor.
    if result["jumlah_pekerjaan"] == 0:
        rb_result = rb.extract(text)
        if rb_result["jumlah_pekerjaan"] > 0:
            _log(f"FAILED: LLM found 0 jobs but rules found "
                 f"{rb_result['jumlah_pekerjaan']}; falling back to rule-based extractor", tag)
            rb_result["_source"] = "rule_based_fallback"
            rb_result["_warnings"] = (rb_result.get("_warnings") or []) + [
                "LLM found 0 jobs; fell back to the rule-based extractor."
            ]
            rb_result["_usage"] = result["_usage"]
            rb_result["_llm_raw"] = raw
            return rb_result, result["_usage"], cost
    return result, result["_usage"], cost


def extract_file_llm(path, model=DEFAULT_MODEL, api_key=None, tag=None):
    result = rb.extract_file(path)
    text = result["text"]
    tag = tag or Path(path).name
    _log(f"file: {path}, text {len(text)} chars", tag)
    out, usage, cost = extract_text_llm(text, model=model, api_key=api_key, tag=tag)
    out["file"] = str(path)
    out["text"] = text
    return out


def _to_csv_value(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return f"{v:.1f}" if v != int(v) else str(int(v))
    return v


def run_csv(csv_path, out_path, model, api_key=None, limit=None):
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
    if limit:
        rows = rows[:limit]
    fields = [
        "nama", "email", "telepon", "kota", "kecamatan", "lokasi_kategori",
        "jenjang_pendidikan", "status_kuliah", "jumlah_pekerjaan",
        "pengalaman_total_bulan", "pengalaman_fnb_bulan",
        "pengalaman_abu_abu_bulan", "rata_lama_kerja_bulan",
        "jumlah_pindah_cepat", "jumlah_pekerjaan_petunjuk_lemah",
        "jumlah_skill_relevan", "ketersediaan_ada", "tipe_kerja",
        "shift_pagi", "shift_siang", "shift_malam", "bisa_weekend",
        "ketersediaan_teks", "format_tanggal",
    ]
    correct = {f: 0 for f in fields}
    compared = {f: 0 for f in fields}
    mismatches = {f: [] for f in fields}
    extracted_rows, total_cost, total_in, total_out, n_fallback = [], 0.0, 0, 0, 0
    for r in rows:
        try:
            pred, usage, cost = extract_text_llm(
                r["teks_cv"], model=model, api_key=api_key, tag=r.get("cv_id"))
        except Exception as exc:  # LLM error on one row: fall back, keep going
            print(f"  {r.get('cv_id', '?')}: LLM error ({exc}); rule-based fallback", file=sys.stderr)
            pred = rb.extract(r["teks_cv"])
            pred["_source"] = "rule_based_fallback"
            pred["_usage"] = {"model": model, "prompt_tokens": 0, "completion_tokens": 0,
                               "cost_usd": 0.0, "cost_estimated": True}
            cost = 0.0
        total_cost += float(cost or 0)
        total_in += pred["_usage"].get("prompt_tokens") or 0
        total_out += pred["_usage"].get("completion_tokens") or 0
        if pred.get("_source") == "rule_based_fallback":
            n_fallback += 1
        out = {"cv_id": r.get("cv_id", ""), "_source": pred.get("_source", "llm")}
        out.update({f: _to_csv_value(rb.public_row(pred).get(f)) for f in fields})
        extracted_rows.append(out)
        for f in fields:
            truth = r.get(f, "")
            if truth == "":
                continue
            compared[f] += 1
            p = out[f]
            if f == "ketersediaan_teks":
                ok = rb.normalise(str(p)) == rb.normalise(str(truth))
            else:
                try:
                    ok = float(p) == float(truth)
                except (TypeError, ValueError):
                    ok = str(p) == str(truth)
            if ok:
                correct[f] += 1
            elif len(mismatches[f]) < 3:
                mismatches[f].append((r.get("cv_id", ""), truth, p))
        print(f"  {r.get('cv_id', '?')}: {pred.get('_source')} "
              f"jobs={pred['jumlah_pekerjaan']} total={pred['pengalaman_total_bulan']} "
              f"cost=${pred['_usage']['cost_usd']:.6f}", flush=True)
    if out_path:
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["cv_id", "_source"] + fields)
            w.writeheader()
            w.writerows(extracted_rows)
        print(f"Wrote {out_path} ({len(extracted_rows)} rows)")
    print(f"\nLLM extractor vs cv_dummy_v2.csv ground truth ({len(rows)} rows, model {model})")
    print(f"{'field':38} {'acc':>6}  n")
    total_c = total_n = 0
    for f in fields:
        n, c = compared[f], correct[f]
        total_c += c
        total_n += n
        print(f"{f:38} {c / n * 100:5.1f}%  {c}/{n}")
        for cv_id, truth, p in mismatches[f]:
            print(f"    e.g. {cv_id}: truth={truth!r} pred={p!r}")
    print(f"{'ALL FIELDS':38} {total_c / total_n * 100:5.1f}%  {total_c}/{total_n}")
    print(f"Rule-based baseline: 96.2% (6458/6712 on all 300 rows).")
    print(f"Fallbacks to rule-based: {n_fallback}/{len(rows)}")
    print(f"Tokens: {total_in} in / {total_out} out; total cost ${total_cost:.4f} "
          f"(${total_cost / max(len(rows), 1):.6f} per CV)")
    return extracted_rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", nargs="?", help="CV file: .pdf, .txt, .docx, .png, .jpg")
    ap.add_argument("--text", help="CV text directly (instead of a file)")
    ap.add_argument("--csv", help="Run over a dummy CSV (teks_cv column) and report accuracy")
    ap.add_argument("--out", help="CSV to write when using --csv")
    ap.add_argument("--limit", type=int, help="Only test the first N rows of --csv")
    ap.add_argument("--json", action="store_true", help="Print the result as JSON")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"OpenRouter model (default {DEFAULT_MODEL})")
    ap.add_argument("--api-key", help="OpenRouter API key (env var or secure connection preferred)")
    ap.add_argument("--quiet", action="store_true", help="Turn off the [LLM] step log (or set LLM_VERBOSE=0)")
    args = ap.parse_args()

    global VERBOSE
    if args.quiet:
        VERBOSE = False

    if args.csv:
        run_csv(args.csv, args.out, args.model, api_key=args.api_key, limit=args.limit)
        return 0
    if args.text:
        text = args.text
    elif args.file:
        try:
            text = rb.extract_file(args.file)["text"]
        except (ValueError, RuntimeError, FileNotFoundError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    else:
        ap.print_help()
        return 0
    try:
        result, _usage, _cost = extract_text_llm(text, model=args.model, api_key=args.api_key)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        out = rb.public_row(result)
        out["jobs"] = result["_jobs"]
        out["warnings"] = result["_warnings"]
        out["_source"] = result.get("_source")
        out["_usage"] = result.get("_usage")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"source: {result.get('_source')}")
        for k, v in rb.public_row(result).items():
            print(f"  {k}: {v}")
        print(f"  usage: {result.get('_usage')}")
        if result["_warnings"]:
            print("  warnings:")
            for w in result["_warnings"]:
                print(f"    - {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
