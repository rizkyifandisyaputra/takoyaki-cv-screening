"""
extract_cv_v2.py -- ASAH Week 2, PDF -> structured row matching cv_dummy_v2.csv
================================================================================
Your friend's dummy file (cv_dummy_v2.csv, 300 rows, received 2026-11-25)
is a different schema from the v1 dummy (240 rows, columns id/nama/teks_cv/
label). v2 has 34 columns, most of them structured facts about the person
and their jobs, plus a rubric score and labels that are *computed* from
those facts, not written in the CV text.

This script is your job in Week 2: take a CV as a PDF (or .txt / .docx,
or a teks_cv string from the CSV) and extract the structured fields
that *are* in the text, in the same column names as cv_dummy_v2.csv,
so the result can be joined / compared with the dataset and fed to
the Week 3 scorer.

    python3 extract_cv_v2.py cv.pdf --json
    python3 extract_cv_v2.py cv.txt
    python3 extract_cv_v2.py --csv cv_dummy_v2.csv --out extracted_v2.csv

What it extracts (v2 column names, in order):
  nama, email, telepon, kota, kecamatan, lokasi_kategori,
  jenjang_pendidikan, status_kuliah,
  jumlah_pekerjaan, pengalaman_total_bulan, pengalaman_fnb_bulan,
  pengalaman_abu_abu_bulan, rata_lama_kerja_bulan,
  jumlah_pindah_cepat, jumlah_pekerjaan_petunjuk_lemah,
  jumlah_skill_relevan,
  ketersediaan_ada, tipe_kerja, shift_pagi, shift_siang, shift_malam,
  bisa_weekend, ketersediaan_teks, format_tanggal

Plus, for the Week 2 demo (backwards compatible with extract_cv_fields_v2):
  pengalaman_fb, bersedia_shift, domisili
  (pengalaman_fb = F&B months > 0; bersedia_shift = availability says
   shift work and weekend; domisili = lokasi_kategori == area_cabang)

What it does NOT extract, on purpose:
  cv_id, template_id, format_file -- these describe the file, not the person.
  skor_rubrik, label_rubrik, label_sintetis, label_manual,
  perlu_dilabeli_manual, tag_kasus -- these are computed / assigned by
  the rubric / labeller from the structured facts. The extractor returns
  the facts; the scorer computes the score. Guessing a label from the
  text would hide that step.

Honest limits, found by testing against all 300 v2 rows (see the
--csv report, and ASAH_Week2_Extraction_Test_v2.md):
  1. Year-only dates (format_tanggal = tahun_saja, 57 rows) do not
     contain months. "helper, 2024-2026" could be 17 months (CV003)
     or any other length; the generator's exact months are not in
     the text. For those jobs months is None, and the totals are
     None too, with a warning. Do not invent a precise number.
  2. F&B vs grey vs other for a job is decided first by its bullet
     task ("memasak..." = F&B, "mengurus administrasi" = other,
     "melayani tamu..." = grey), then by a specific title
     (barista/server/tukang masak = F&B, penjaga toko/kios = grey,
     kurir/teknisi = other). A generic title at a generic employer
     ("Staff - Berkah Jaya", no bullet) has no signal in the text;
     the extractor guesses F&B (the majority class for those jobs)
     and flags it as low confidence. About 7 of 300 rows are like
     that, so fnb/abu will not be 100% -- and that is a property
     of the dummy data, not a bug to paper over.
  3. "Present" / "Sekarang" is read as Nov 2026, the month the v2
     file was made (verified: CV002 Dec 2024-Present + Jun 2023-Oct
     2024 = 39 months only with Present = Nov 2026).
  4. A scanned / image-only PDF has no text layer; pdftotext
     returns nothing. Since 2026-11-26 the script OCRs it instead:
     tesseract if installed (Colab: !apt install tesseract-ocr),
     else RapidOCR from ~/workspace/ocr-venv on this VM
     (pip install rapidocr-onnxruntime there). OCR text is
     normalised for glued words ("Maret2023", "RestoranBoga")
     and parsed with global fallbacks, because two-column OCR
     interleaves the sections. OCR can still misread words
     ("meja pelayan" -> "mejaelayan"), so treat OCR results
     as lower confidence than text PDFs.

  5. Creative CVs (2026-11-26, Harim Dabuk test): job title
     and dates on separate lines, full month names
     ("Maret 2023 - Sekarang"), "Sarjana" = S1, a phone that
     is not an 08 number, a kota outside the v2 list, skills
     phrased differently ("Layanan Pelanggan", "Customer
     Service"). Those are now handled; see the creative test
     report. The skill synonyms are approximations, counted
     as distinct relevant skills, never twice.

No new installs for text PDFs: .pdf via pdftotext (poppler,
already on this VM), .docx via python-docx 1.1.0 (already
installed), .txt as UTF-8. OCR needs tesseract or the
RapidOCR venv above. No LLM API, no scikit-learn needed here.
"""

import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

# "Present" / "Sekarang" means this month in the v2 file. See docstring.
REFERENCE_YEAR, REFERENCE_MONTH = 2026, 11

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "may": 5,
    "jun": 6, "jul": 7, "agu": 8, "aug": 8, "sep": 9,
    "okt": 10, "oct": 10, "nov": 11, "des": 12, "dec": 12,
}
# Full month names first, so "Maret" matches before "Mar" (the
# parse code takes the first 3 letters, "mar" -> 3, which works
# for Januari/Februari/Maret/April/Juni/Juli/Agustus/September/
# Oktober/November/Desember too). Creative CVs write full names:
# "Maret 2023 - Sekarang", "Mei 2021 - Februari 2023".
MONTH_RE = (
    r"(?:Januari|Jan|Februari|Feb|Maret|Mar|April|Apr|Mei|May|"
    r"Juni|Jun|Juli|Jul|Agustus|Agu|Aug|September|Sep|Oktober|Okt|"
    r"Oct|November|Nov|Desember|Des|Dec)"
)

# kecamatan -> kota, learned from cv_dummy_v2.csv (each kecamatan maps
# to exactly one kota in the 300 rows).
KECAMATAN_TO_KOTA = {
    "Beji": "Depok", "Bogor Barat": "Bogor", "Bogor Tengah": "Bogor",
    "Bogor Timur": "Bogor", "Bogor Utara": "Bogor",
    "Bojonggede": "Kabupaten Bogor", "Cibinong": "Kabupaten Bogor",
    "Parung": "Kabupaten Bogor",
    "Cimanggis": "Depok", "Limo": "Depok", "Pancoran Mas": "Depok",
    "Sukmajaya": "Depok",
    "Ciputat": "Tangerang Selatan", "Ciputat Timur": "Tangerang Selatan",
    "Pamulang": "Tangerang Selatan", "Pondok Aren": "Tangerang Selatan",
    "Serpong": "Tangerang Selatan",
    "Jagakarsa": "Jakarta Selatan", "Pasar Minggu": "Jakarta Selatan",
    "Cakung": "Jakarta Timur",
    "Bekasi Selatan": "Bekasi", "Cikarang Utara": "Kabupaten Bekasi",
    "Karawang Barat": "Karawang", "Cipondoh": "Kota Tangerang",
    "Cikole": "Kota Sukabumi",
    "Tanah Sareal": "Bogor",
}
KOTA_LIST = [
    "Kabupaten Bogor", "Kabupaten Bekasi", "Tangerang Selatan",
    "Jakarta Selatan", "Jakarta Timur", "Kota Tangerang",
    "Kota Sukabumi", "Bogor", "Depok", "Bekasi", "Karawang",
]
# Creative / real CVs can live anywhere, not only in the v2
# cities. A small gazetteer for the address line; any kota not
# in the branch area is "jauh" for Takoyaki, same as v2 logic.
GENERAL_KOTA = [
    "Banjarnegara", "Jakarta", "Bandung", "Semarang", "Surabaya",
    "Yogyakarta", "Cirebon", "Tasikmalaya", "Sukabumi", "Cianjur",
    "Purwokerto", "Tegal", "Magelang", "Solo", "Malang", "Kediri",
    "Medan", "Palembang", "Makassar", "Denpasar", "Balikpapan",
    "Pontianak", "Banjarmasin", "Pekanbaru", "Padang", "Batam",
]
# kecamatan whose rows are area_cabang in v2; the rest of the known
# kecamatan are sekitar, any other kota is jauh.
AREA_KECAMATAN = {
    "Beji", "Bogor Barat", "Bogor Tengah", "Bogor Timur", "Bogor Utara",
    "Cimanggis", "Ciputat", "Ciputat Timur", "Limo", "Pamulang",
    "Pancoran Mas", "Sukmajaya", "Tanah Sareal",
}
SEKITAR_KECAMATAN = {
    "Bojonggede", "Cibinong", "Jagakarsa", "Parung", "Pasar Minggu",
    "Pondok Aren", "Serpong",
}

# Skills that count as relevant in v2. Verified: counting exactly
# these 8 in the skills section reproduces jumlah_skill_relevan
# on 300/300 rows. The other 6 skills in the pool (fotografi,
# desain grafis, mengemudi motor, microsoft excel, bahasa inggris
# dasar, mengetik cepat) do not count.
RELEVANT_SKILLS = {
    "mengoperasikan kasir",
    "memasak makanan cepat saji",
    "melayani pelanggan",
    "menjaga kebersihan dapur",
    "komunikasi dengan pelanggan",
    "kerja tim",
    "penguasaan stok bahan",
    "pembayaran digital (qris)",
}

# Creative CVs phrase skills differently ("Layanan Pelanggan",
# "Persiapan Makanan", "Penanganan Uang Tunai"). Map those to
# the v2 relevant skill they mean. This is an approximation,
# documented as such: it counts a *distinct* relevant skill,
# so one creative line can never count twice.
SKILL_SYNONYMS = {
    "layanan pelanggan": "melayani pelanggan",
    "pelayanan pelanggan": "melayani pelanggan",
    "persiapan makanan": "memasak makanan cepat saji",
    "memasak": "memasak makanan cepat saji",
    "penanganan uang tunai": "mengoperasikan kasir",
    "penanganan kas": "mengoperasikan kasir",
    "keamanan pangan": "menjaga kebersihan dapur",
    "kebersihan dapur": "menjaga kebersihan dapur",
    "kerja sama tim": "kerja tim",
    "kerjasama tim": "kerja tim",
    "keterampilan interpersonal": "komunikasi dengan pelanggan",
    "komunikasi": "komunikasi dengan pelanggan",
    "manajemen inventaris": "penguasaan stok bahan",
    "pengelolaan stok": "penguasaan stok bahan",
    "pembayaran digital": "pembayaran digital (qris)",
    "kasir": "mengoperasikan kasir",
    "customer service": "melayani pelanggan",
    "cashier": "mengoperasikan kasir",
    "cooking": "memasak makanan cepat saji",
    "food preparation": "memasak makanan cepat saji",
    "teamwork": "kerja tim",
}

# Bullet tasks under a job. Food tasks -> F&B, admin/stock/delivery/
# production -> other, "melayani tamu..." -> grey (abu-abu).
FNB_TASKS = [
    "menyiapkan pesanan dan melayani pelanggan di outlet",
    "melayani pembeli, mencatat pesanan, dan menyajikan menu",
    "membantu memasak dan menyiapkan bahan sesuai menu",
    "mengolah bahan makanan dan menjaga kebersihan dapur",
]
ABU_TASKS = [
    "melayani tamu dan membantu kebutuhan pelanggan",
    "melayani pembayaran dan menata barang dagangan",
]
OTHER_TASKS = [
    "mengurus administrasi dan arsip harian",
    "mencatat stok dan merapikan barang di gudang",
    "mengantar paket ke pelanggan sesuai rute",
    "memeriksa hasil produksi dan melaporkan kerusakan",
]

# Specific job titles. Generic titles are staff, staff outlet,
# part timer, karyawan, helper, crew (without a qualifier).
FNB_TITLES = [
    "barista", "server", "pelayan", "tukang masak", "cook helper",
    "crew dapur", "kasir resto", "pekerja restoran",
    "karyawan restoran", "staf restoran",
]
# "Pelayan hotel" is grey in v2, not F&B: a hotel server's months
# count as abu_abu, e.g. CV082 / CV154 / CV234. Check the longer
# phrase before the plain "pelayan" in FNB_TITLES.
ABU_TITLES = [
    "pelayan hotel", "penjaga toko", "penjaga kios",
    "kasir minimarket", "kasir toko",
]
OTHER_TITLES = [
    "kurir", "teknisi bengkel", "operator produksi", "spg",
    "sales counter hp", "admin gudang", "staff retail",
]
FNB_EMPLOYER_WORDS = [
    "cafe", "resto", "restoran", "rumah makan", "kedai", "warung",
    "dapur", "kantin", "kopi", "boga",
]
ABU_EMPLOYER_WORDS = ["toko", "kios", "minimarket", "konter"]
OTHER_EMPLOYER_WORDS = ["bengkel", "pabrik"]

TYPO_FIXES = {
    "penglaman": "pengalaman",
    "pengalman": "pengalaman",
    "berseda": "bersedia",
    "bersdia": "bersedia",
    "pelangan": "pelanggan",
    "pendidikn": "pendidikan",
}


def normalise(text):
    s = text.lower()
    for typo, fixed in TYPO_FIXES.items():
        s = s.replace(typo, fixed)
    # pypdf (and some OCR) space out headings: "s k i l l s",
    # "w o r k   e x p e r i e n c e". Join runs of single
    # letters; a gap of 2+ spaces survives as a word break,
    # so the second becomes "work experience", not
    # "workexperience". Only used for matching, never for
    # extracting values, so joining is safe here.
    s = re.sub(r"\b(?:[a-z] ){2,}[a-z]\b",
               lambda m: m.group(0).replace(" ", ""), s)
    return re.sub(r"\s+", " ", s).strip()


def normalise_ocr_text(text):
    """Fix the usual OCR gluing: "Maret2023", "RestoranBoga",
    "LayananPelanggan-Ahli", "Banjarnegara,02536,". Only used
    on OCR output, never on clean pdftotext text, so it cannot
    break a v2 email like santoso2@... (lines with @ are left
    alone for the letter-digit split).
    """
    out = []
    for line in text.splitlines():
        line = re.sub(r"([a-z])([A-Z])", r"\1 \2", line)
        if "@" not in line:
            line = re.sub(r"([A-Za-z])(\d)", r"\1 \2", line)
            line = re.sub(r"(\d)([A-Za-z])", r"\1 \2", line)
        line = re.sub(r",(\S)", r", \1", line)
        out.append(line)
    return "\n".join(out)


def section(text, headers, stop_headers):
    """Return the text under the first matching header line, or ''.

    Header matching is on the normalised line (lowercase + the
    generator's typos fixed), so 'pengalman' matches 'pengalaman'
    and 'pendidikn' matches 'pendidikan'.
    """
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if normalise(line.strip()) in headers:
            start = i + 1
            break
    if start is None:
        return ""
    out = []
    for line in lines[start:]:
        if normalise(line.strip()) in stop_headers:
            break
        out.append(line)
    return "\n".join(out).strip()


EXP_HEADERS = {
    "pengalaman kerja", "experience", "pengalaman", "riwayat pekerjaan",
    "work experience",
}
SKILL_HEADERS = {"keterampilan", "skills", "skill", "keahlian"}
AVAIL_HEADERS = {"ketersediaan", "availability", "kesediaan kerja"}
ALL_HEADERS = EXP_HEADERS | SKILL_HEADERS | AVAIL_HEADERS | {
    "data pribadi", "ringkasan", "summary", "profil", "profile",
    "tentang saya", "pendidikan", "education", "detail kontak",
    "contact", "referensi", "references",
}


def parse_month_year(s):
    m = re.match(rf"({MONTH_RE})\s+(\d{{4}})", s.strip(), re.I)
    if not m:
        return None
    return (int(m.group(2)), MONTHS[m.group(1).lower()[:3]])


def parse_mm_yyyy(s):
    m = re.match(r"(\d{2})/(\d{4})", s.strip())
    if not m:
        return None
    return (int(m.group(2)), int(m.group(1)))


def months_between(a, b):
    return (b[0] - a[0]) * 12 + (b[1] - a[1])


def parse_date_range(text):
    """Return (start, end, is_current, has_months).

    start/end are (year, month) or None. has_months is False for
    year-only ranges like '2024-2026', where the exact months are
    not in the text at all.
    """
    text = text.strip()
    # Split the line on the date separator and parse each side as a
    # date token. This avoids group-index bugs with the month names.
    def parse_token(tok):
        tok = tok.strip()
        if tok.lower() in ("sekarang", "present"):
            return (REFERENCE_YEAR, REFERENCE_MONTH), True, True
        if re.fullmatch(r"\d{2}/\d{4}", tok):
            return parse_mm_yyyy(tok), False, True
        m = re.match(rf"({MONTH_RE})\s+(\d{{4}})$", tok, re.I)
        if m:
            return (int(m.group(2)), MONTHS[m.group(1).lower()[:3]]), False, True
        if re.fullmatch(r"\d{4}", tok):
            return (int(tok), None), False, False
        return None, False, False

    m = re.search(
        rf"(\d{{2}}/\d{{4}}|{MONTH_RE}\s+\d{{4}}|\d{{4}})\s*-\s*"
        rf"(\d{{2}}/\d{{4}}|{MONTH_RE}\s+\d{{4}}|\d{{4}}|Sekarang|Present)",
        text, re.I,
    )
    if not m:
        return None, None, False, False
    start, _, has_months_start = parse_token(m.group(1))
    end, current, has_months_end = parse_token(m.group(2))
    return start, end, current, bool(has_months_start and has_months_end)


def _parse_job_lines(lines, global_scan=False):
    """One pass over job-section lines (or, in global_scan mode,
    over the whole CV) turning title lines + date lines into jobs.
    In global_scan mode a pending title must carry a separator
    (comma / at / di / | / -), so a name line or a university
    line cannot become a job.
    """
    jobs = []
    current = None
    pending_title = None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if global_scan and normalise(line) in ALL_HEADERS:
            continue
        if global_scan and any(w in normalise(line) for w in (
            "universitas", "sekolah", "pendidikan", "smk", "sma", "smp",
        )):
            continue
        if line.startswith("-") or line.startswith("\u2022") or line.startswith("\u00b7"):
            if current is not None:
                current["tasks"].append(line.lstrip("-\u2022\u00b7 ").strip())
            continue
        start, end, is_current, has_months = parse_date_range(line)
        if start is not None and re.fullmatch(
            rf"({MONTH_RE}\s+\d{{4}}|\d{{2}}/\d{{4}}|\d{{4}})\s*-\s*"
            rf"({MONTH_RE}\s+\d{{4}}|\d{{2}}/\d{{4}}|\d{{4}}|Sekarang|Present)",
            line, re.I,
        ):
            if pending_title is not None:
                current = {"line": pending_title + " (" + line + ")",
                           "start": start, "end": end,
                           "current": is_current, "has_months": has_months, "tasks": []}
                jobs.append(current)
                pending_title = None
                continue
            # A bare date range with no title above it is an
            # education date ("2017-2021"), not a job. Skip it.
            continue
        if start is not None:
            current = {"line": line, "start": start, "end": end,
                       "current": is_current, "has_months": has_months, "tasks": []}
            jobs.append(current)
            pending_title = None
            continue
        if ("," in line or " di " in line.lower() or " at " in line.lower()
                or "|" in line or " - " in line) and len(line.split()) <= 8 \
                and line[0].isupper():
            # Uppercase first letter: a wrapped task sentence in
            # OCR text starts lowercase ("yang serba cepat, ...")
            # and must not become a job title.
            pending_title = line
            continue
        if current is not None:
            continue
        if not global_scan and len(line.split()) <= 5 and re.search(r"[A-Za-z]", line):
            pending_title = line
            continue
    if pending_title is not None:
        jobs.append({"line": pending_title, "start": None, "end": None,
                     "current": False, "has_months": False, "tasks": []})
    for job in jobs:
        if job["has_months"] and job["start"] and job["end"]:
            job["months"] = months_between(job["start"], job["end"])
        else:
            job["months"] = None
        job["category"] = classify_job(job)
        job["weak"] = is_weak_job(job)
    return jobs


def parse_jobs(text):
    """Parse the experience section into a list of job dicts."""
    sec = section(text, EXP_HEADERS, ALL_HEADERS)
    if not sec:
        return _parse_job_lines(text.splitlines(), global_scan=True)
    low = normalise(sec)
    if "belum ada pengalaman" in low or "belum memiliki pengalaman" in low:
        return []
    jobs = _parse_job_lines(sec.splitlines())
    if jobs:
        return jobs
    # Two-column / OCR text interleaves the sections, so the
    # experience section may be empty even though the jobs are
    # in the text. Fall back to scanning the whole CV.
    return _parse_job_lines(text.splitlines(), global_scan=True)


def _title_employer(line):
    """Split a job line into (title, employer) as best we can."""
    s = line.strip()
    # Template 1: "Title | Employer | dates"
    if " | " in s:
        parts = [p.strip() for p in s.split("|")]
        return parts[0].lower(), parts[1].lower() if len(parts) > 1 else ""
    # Creative: "Pekerja Restoran, Restoran Boga Group (dates)"
    # Strip the date part first, then split on the comma. Only
    # when the part after the comma is a real employer name, not
    # a date: template 3 is "title di employer, 2024-2026", where
    # the comma is followed by a year, not an employer.
    s_no_date = re.sub(r"\(.*?\)\s*$", "", s).strip()
    if ", " in s_no_date and " - " not in s_no_date:
        first, second = [p.strip() for p in s_no_date.split(", ", 1)]
        if (not re.search(r"\d", first) and " di " not in first.lower()
                and " at " not in first.lower()
                and re.search(r"[A-Za-z]", second)
                and not re.match(r"(\d{4}|\d{2}/|Jan|Feb|Mar|Apr|Mei|May|Jun|Jul|Agu|Aug|Sep|Okt|Oct|Nov|Des|Dec)", second, re.I)):
            return first.lower(), second.lower()
    # Template 2/4: "Title at Employer (dates)" / "Title - Employer (dates)"
    s2 = re.sub(r"\(.*?\)\s*$", "", s)
    s2 = re.sub(r"\d{2}/\d{4}.*$", "", s2).strip()
    s2 = re.sub(rf"{MONTH_RE}\s+\d{{4}}.*$", "", s2, flags=re.I).strip()
    m = re.search(r"\s+at\s+(.+)$", s2, re.I)
    if m:
        return s2[: m.start()].strip().lower(), m.group(1).strip().lower()
    m = re.search(r"\s+-\s+(.+)$", s2)
    if m:
        return s2[: m.start()].strip().lower(), m.group(1).strip().lower()
    # Template 3: "title di employer, dates"
    m = re.search(r"\s+di\s+(.+?)(?:,|$)", s2, re.I)
    if m:
        return s2[: m.start()].strip().lower(), m.group(1).strip().lower()
    return s2.lower(), ""


def classify_job(job):
    """Return 'fnb', 'abu' or 'other' for one parsed job."""
    low_tasks = " | ".join(normalise(t) for t in job["tasks"])
    for t in FNB_TASKS:
        if t in low_tasks:
            return "fnb"
    for t in ABU_TASKS:
        if t in low_tasks:
            return "abu"
    for t in OTHER_TASKS:
        if t in low_tasks:
            return "other"
    # Creative CVs write free-form task sentences, not the v2
    # bullet phrases. Fall back to keywords in those sentences.
    if any(w in low_tasks for w in (
        "restoran", "makanan", "pelayan", "bartender", "kasir",
        "dapur", "menu", "pelanggan",
    )):
        return "fnb"
    if any(w in low_tasks for w in (
        "administrasi", "gudang", "paket", "produksi", "arsip",
    )):
        return "other"
    title, employer = _title_employer(job["line"])
    # ABU before FNB: "pelayan hotel" contains "pelayan".
    for t in ABU_TITLES:
        if t in title:
            return "abu"
    for t in FNB_TITLES:
        if t in title:
            return "fnb"
    for t in OTHER_TITLES:
        if t in title:
            return "other"
    # Staff Counter is F&B in v2 (cafe counter), unless the employer
    # is a shop / workshop.
    if "staff counter" in title:
        return "fnb"
    for w in FNB_EMPLOYER_WORDS:
        if w in employer:
            return "fnb"
    for w in ABU_EMPLOYER_WORDS:
        if w in employer:
            return "abu"
    for w in OTHER_EMPLOYER_WORDS:
        if w in employer:
            return "other"
    # Generic title at a generic employer: no signal in the text.
    # F&B is the majority class for those jobs in v2, so guess it
    # and let the caller flag low confidence.
    return "fnb"


def is_weak_job(job):
    """A job is weak evidence when both its title and its employer
    are generic: no specific title, and no type word in the employer
    (cafe/resto/toko/bengkel/...). Verified against v2 singles."""
    title, employer = _title_employer(job["line"])
    specific_title = any(
        t in title for t in FNB_TITLES + ABU_TITLES + OTHER_TITLES
    ) or "staff counter" in title
    if specific_title:
        return False
    type_words = FNB_EMPLOYER_WORDS + ABU_EMPLOYER_WORDS + OTHER_EMPLOYER_WORDS
    if any(w in employer for w in type_words):
        return False
    return True


def extract(text):
    """Extract v2 structured fields from plain CV text."""
    warnings = []
    low = normalise(text)

    # ---- identity ----
    nama = ""
    m = re.search(r"Nama:\s*(.+)", text)
    if m:
        nama = m.group(1).strip()
    else:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        for i, line in enumerate(lines):
            if not line or line.lower() in ("curriculum vitae", "data pribadi"):
                continue
            # First content line is the name in templates 2/3/4.
            if re.search(r"[A-Za-z]", line) and "@" not in line and len(line.split()) <= 4:
                nama = line
                # A big heading can split the name over two lines:
                # "Sari" then "Putri". Join a following single word.
                if len(line.split()) == 1 and i + 1 < len(lines):
                    nxt = lines[i + 1]
                    if (len(nxt.split()) == 1 and re.search(r"[A-Za-z]", nxt)
                            and "@" not in nxt
                            and normalise(nxt) not in ALL_HEADERS):
                        nama = line + " " + nxt
                break
    nama = " ".join(w.capitalize() for w in nama.split()) if nama else ""

    email = ""
    m = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    if m:
        email = m.group(0).lower()

    telepon = ""
    # Labelled first, then any phone-like number. Creative CVs
    # write "(665) 773 5878" or "0812 3456 7890" with no label
    # and no 08 prefix, so keep the digits as written instead
    # of dropping non-08 numbers. Only +62 is normalised to 0.
    m = re.search(r"(?:Telepon|Telp|Phone|hp)\s*:\s*([+\d][\d\s\-()]{8,})", text, re.I)
    raw = m.group(1) if m else None
    if not raw:
        m2 = re.search(r"\+62[\d\s\-()]{8,}", text)
        raw = m2.group(0) if m2 else None
    if not raw:
        m3 = re.search(r"\(?\d{3,4}\)?[\s\-]\d{3,4}[\s\-]\d{3,4}", text)
        raw = m3.group(0) if m3 else None
    if not raw:
        # OCR glues the groups: "(665)7735878" has no separator
        # between them. Take a 9-13 digit run (not a 4-digit year
        # or a 5-digit postcode).
        m4 = re.search(r"\(?\d{3}\)?\s*\d{3,4}\s*\d{3,4}", text)
        raw = m4.group(0) if m4 else None
    if raw:
        digits = re.sub(r"\D", "", raw)
        if digits.startswith("62"):
            digits = "0" + digits[2:]
        telepon = digits

    # ---- location ----
    kecamatan = ""
    for kec in sorted(KECAMATAN_TO_KOTA, key=len, reverse=True):
        if kec.lower() in low:
            kecamatan = kec
            break
    kota = KECAMATAN_TO_KOTA.get(kecamatan, "")
    if not kota:
        # Earliest kota mentioned in the text, not list order:
        # the home address comes before the job locations, so
        # "Depok" in the contact block beats "Bogor" in a job.
        hits = []
        for k in KOTA_LIST + GENERAL_KOTA:
            i = low.find(k.lower())
            if i >= 0:
                hits.append((i, k))
        if hits:
            kota = min(hits)[1]
    if kecamatan in AREA_KECAMATAN:
        lokasi = "area_cabang"
    elif kecamatan in SEKITAR_KECAMATAN:
        lokasi = "sekitar"
    elif kota in ("Bogor", "Depok"):
        lokasi = "area_cabang"
    elif kota:
        lokasi = "jauh"
    else:
        lokasi = ""

    # ---- education ----
    edu_sec = section(text, {"pendidikan", "education"}, ALL_HEADERS)
    edu_text = edu_sec if edu_sec else text
    # Creative CVs write "Sarjana Pariwisata" or just "SMA",
    # not the v2 codes "S1" / "SMA/SMK". Take the FIRST level
    # word in the education section, not any word in it:
    # "SMP - SMK Swasta 12 Bogor" is SMP, the SMK is the
    # school name, not the graduate's level.
    def _first_level(s):
        s = normalise(s)
        hits = []
        for pat, lvl in (
            (r"sarjana", "S1"), (r"magister", "S1"), (r"\bs1\b", "S1"),
            (r"diploma", "D3"), (r"\bd3\b", "D3"),
            (r"\bsma\b", "SMA_SMK"), (r"\bsmk\b", "SMA_SMK"),
            (r"\bsmp\b", "SMP"),
        ):
            m = re.search(pat, s)
            if m:
                hits.append((m.start(), lvl))
        return min(hits)[1] if hits else ""
    jenjang = _first_level(edu_text)
    if not jenjang:
        jenjang = _first_level(low)
    if not jenjang:
        for level in ("SMA/SMK", "S1", "D3", "SMP"):
            if level.lower() in normalise(edu_text):
                jenjang = level.replace("/", "_")
                break
    if not jenjang:
        # Fall back to the summary line ("Lulusan SMA/SMK ...").
        for level in ("SMA/SMK", "S1", "D3", "SMP"):
            if level.lower() in low:
                jenjang = level.replace("/", "_")
                break
        if not jenjang and "sarjana" in low:
            jenjang = "S1"
    status_kuliah = 1 if ("mahasiswa aktif" in low or "setelah jam kuliah" in low) else 0

    # ---- jobs ----
    jobs = parse_jobs(text)
    n_jobs = len(jobs)
    known_months = [j["months"] for j in jobs if j["months"] is not None]
    unknown_months = any(j["months"] is None for j in jobs)
    if unknown_months:
        warnings.append(
            "tahun_saja: at least one job has year-only dates, so exact "
            "months are not in the text; pengalaman_*_bulan is None, "
            "not a guessed number."
        )
    if n_jobs:
        total = sum(known_months) if not unknown_months else None
        fnb = (
            sum(j["months"] for j in jobs if j["category"] == "fnb")
            if not unknown_months else None
        )
        abu = (
            sum(j["months"] for j in jobs if j["category"] == "abu")
            if not unknown_months else None
        )
    else:
        total, fnb, abu = 0, 0, 0
    rata = (total / n_jobs) if (total is not None and n_jobs) else None
    cepat = sum(
        1 for j in jobs
        if (not j["current"]) and j["months"] is not None and j["months"] < 6
    )
    weak = sum(1 for j in jobs if j["weak"])
    if any(j["weak"] and not j["tasks"] for j in jobs):
        warnings.append(
            "generic title at a generic employer with no task bullet: "
            "F&B vs other is a guess (majority class), low confidence."
        )

    # Date format used in the experience section. Fall back to
    # the whole text: in OCR / two-column CVs the section may
    # be split across the page and section() returns "".
    exp_sec = section(text, EXP_HEADERS, ALL_HEADERS)
    if not exp_sec and jobs:
        exp_sec = text
    if re.search(r"\d{2}/\d{4}", exp_sec):
        fmt = "mm/yyyy"
    elif re.search(rf"{MONTH_RE}\s+\d{{4}}", exp_sec, re.I):
        fmt = "bulan_tahun"
    elif re.search(r"\b\d{4}\s*-\s*(\d{4}|sekarang)", exp_sec, re.I):
        fmt = "tahun_saja"
    else:
        fmt = ""

    # ---- skills ----
    skill_sec = section(text, SKILL_HEADERS, ALL_HEADERS)
    # v2 lists skills as "- skill" bullets; creative CVs list
    # them as plain lines, "Layanan Pelanggan - Ahli". Take
    # both: bullet text, and each plain line's text before " - ".
    listed = [s.strip().lower() for s in re.findall(r"-\s*(.+)", skill_sec)]
    for line in skill_sec.splitlines():
        line = line.strip()
        if not line or line.startswith("-"):
            continue
        # "Layanan Pelanggan - Ahli" or OCR "Layanan Pelanggan-Ahli"
        listed.append(re.split(r"\s*-\s*", line)[0].strip().lower())
    if not listed:
        # Two-column / OCR text: the skills section may be split
        # across the page. Scan the whole CV for skill lines.
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("-"):
                continue
            listed.append(re.split(r"\s*-\s*", line)[0].strip().lower())
    # Normalise "(QRIS)" capitalisation so it matches the pool.
    listed = [s.replace("(qris)", "(qris)").strip() for s in listed]
    # Count distinct relevant skills, exact or via synonym.
    found_relevant = set()
    for s in listed:
        if s in RELEVANT_SKILLS:
            found_relevant.add(s)
            continue
        for syn, target in SKILL_SYNONYMS.items():
            if syn in s:
                found_relevant.add(target)
                break
    n_relevant = len(found_relevant)

    # ---- availability ----
    avail_sec = section(text, AVAIL_HEADERS, ALL_HEADERS)
    if not avail_sec.strip():
        ketersediaan_ada = 0
        tipe_kerja, shift_pagi, shift_siang, shift_malam, bisa_weekend = "", None, None, None, None
        ketersediaan_teks = ""
    else:
        ketersediaan_ada = 1
        ketersediaan_teks = " ".join(avail_sec.split())
        a = normalise(avail_sec)
        if "full time" in a or "penuh waktu" in a:
            tipe_kerja = "full_time"
        elif "part time" in a or "paruh waktu" in a:
            tipe_kerja = "part_time"
        else:
            tipe_kerja = ""
        shift_pagi = 1 if "pagi" in a or "morning" in a else 0
        shift_siang = 1 if "siang" in a or "afternoon" in a else 0
        shift_malam = 1 if "malam" in a or "night" in a else 0
        if "all shifts" in a or "semua shift" in a:
            shift_pagi = shift_siang = shift_malam = 1
        if "tidak bisa weekend" in a or "tidak bisa kerja weekend" in a:
            bisa_weekend = 0
        elif ("bisa weekend" in a or "bersedia kerja weekend" in a
              or "termasuk akhir pekan" in a or "bisa masuk akhir pekan" in a
              or "sabtu dan minggu" in a or "weekend" in a
              or "akhir pekan" in a):
            bisa_weekend = 1
        else:
            bisa_weekend = None

    # ---- derived booleans for the Week 2 demo ----
    pengalaman_fb = bool(fnb) if fnb is not None else False
    bersedia_shift = bool(
        ketersediaan_ada == 1
        and (shift_pagi or shift_siang or shift_malam)
        and bisa_weekend == 1
    )
    domisili = lokasi == "area_cabang"

    return {
        "nama": nama,
        "email": email,
        "telepon": telepon,
        "kota": kota,
        "kecamatan": kecamatan,
        "lokasi_kategori": lokasi,
        "jenjang_pendidikan": jenjang,
        "status_kuliah": status_kuliah,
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
        "shift_pagi": shift_pagi,
        "shift_siang": shift_siang,
        "shift_malam": shift_malam,
        "bisa_weekend": bisa_weekend,
        "ketersediaan_teks": ketersediaan_teks,
        "format_tanggal": fmt,
        # derived, for the demo
        "pengalaman_fb": pengalaman_fb,
        "bersedia_shift": bersedia_shift,
        "domisili": domisili,
        # debug / audit, not v2 columns
        "_jobs": jobs,
        "_warnings": warnings,
    }


# ---- file reading (PDF / DOCX / TXT), same tools as extract_cv_file.py ----

def text_from_txt(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def text_from_docx(path):
    import docx

    doc = docx.Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(p for p in parts if p.strip())


def _ocr_image_tesseract(img_path):
    import shutil

    if not shutil.which("tesseract"):
        return None
    result = subprocess.run(
        ["tesseract", str(img_path), "stdout", "--psm", "6", "-l", "ind+eng"],
        capture_output=True, text=True, timeout=120,
    )
    if result.returncode != 0:
        # Indonesian pack may be missing; try English only.
        result = subprocess.run(
            ["tesseract", str(img_path), "stdout", "--psm", "6", "-l", "eng"],
            capture_output=True, text=True, timeout=120,
        )
    return result.stdout if result.returncode == 0 else None


def _ocr_image_rapidocr(img_path):
    """RapidOCR (pip install rapidocr-onnxruntime). First tries an
    in-process import (works when rapidocr is installed in the
    current environment, e.g. Colab), then the ocr-venv on this VM
    (~/workspace/ocr-venv, created 2026-11-26 because tesseract-ocr
    is not in apt here). Returns None if the package is missing."""
    try:
        from rapidocr_onnxruntime import RapidOCR

        eng = RapidOCR()
        res, _ = eng(str(img_path))
        return "\n".join(t for _, t, _ in (res or []))
    except Exception:
        pass
    venv_py = Path.home() / "workspace" / "ocr-venv" / "bin" / "python"
    if not venv_py.exists():
        return None
    code = (
        "import sys\n"
        "from rapidocr_onnxruntime import RapidOCR\n"
        "eng = RapidOCR()\n"
        "res, _ = eng(sys.argv[1])\n"
        "print('\\n'.join(t for _, t, _ in (res or [])))\n"
    )
    result = subprocess.run(
        [str(venv_py), "-c", code, str(img_path)],
        capture_output=True, text=True, timeout=180,
    )
    return result.stdout if result.returncode == 0 else None


def text_from_image(path):
    """OCR one image file (.png/.jpg/.jpeg)."""
    for fn in (_ocr_image_tesseract, _ocr_image_rapidocr):
        text = fn(path)
        if text and text.strip():
            return normalise_ocr_text(text)
    raise ValueError(
        "OCR is not available: install tesseract-ocr "
        "(Colab: !apt install tesseract-ocr) or pip install "
        "rapidocr-onnxruntime in ~/workspace/ocr-venv"
    )


def text_from_pdf(path):
    """PDF to text, without needing any system tool.

    Tries, in order:
      1. pdftotext (poppler) if it is installed,
      2. pypdf (pure Python, pip install pypdf) for the text layer,
      3. for an image-only / scanned PDF, the images embedded in
         the PDF, read with pypdf and OCRed,
      4. pdfimages (poppler) + OCR, if poppler is installed.
    Step 1 used to be the only path and it called pdftotext
    without checking it exists, so on Windows (no poppler) every
    PDF died with [WinError 2] while PNGs worked fine, because
    PNGs only need OCR. Fixed 2026-11-30: poppler is now
    optional everywhere.
    """
    import shutil
    import tempfile

    if shutil.which("pdftotext"):
        result = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"],
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
    images = []
    reader = None
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
    except ImportError:
        reader = None
    if reader is not None:
        try:
            text = "\n".join(
                (p.extract_text(extraction_mode="layout") or "")
                for p in reader.pages
            )
        except TypeError:  # old pypdf without layout mode
            text = "\n".join((p.extract_text() or "") for p in reader.pages)
        if text.strip():
            return text
        for page in reader.pages:
            try:
                page_images = page.images
            except ImportError:
                page_images = []  # pypdf needs pillow for images
            for img in page_images:
                try:
                    images.append((img.name, img.data))
                except Exception:
                    continue
    if images:
        texts = []
        with tempfile.TemporaryDirectory() as tmp:
            for name, data in images:
                suffix = Path(name).suffix.lower() or ".jpg"
                img_path = Path(tmp) / f"img{suffix}"
                img_path.write_bytes(data)
                try:
                    texts.append(text_from_image(img_path))
                except ValueError:
                    continue
        if any(t.strip() for t in texts):
            return "\n".join(texts)
    # No text layer: image-only / scanned PDF. Extract the
    # embedded images with pdfimages and OCR them, instead
    # of giving up. This is what makes the Harim Dabuk CV work.
    if not shutil.which("pdfimages"):
        raise ValueError(
            "no text extracted from this file "
            "(a scanned / image-only PDF has no text layer). "
            "Install pypdf and pillow (pip install pypdf pillow) "
            "or poppler (pdftotext/pdfimages) so the extractor "
            "can read it."
        )
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["pdfimages", "-j", str(path), f"{tmp}/page"],
            capture_output=True, timeout=60,
        )
        pages = sorted(Path(tmp).glob("page-*"))
        if not pages:
            raise ValueError(
                "no text extracted from this file "
                "(a scanned / image-only PDF has no text layer) "
                "and no images were found in it"
            )
        texts = []
        for img in pages:
            try:
                texts.append(text_from_image(img))
            except ValueError:
                continue
        if not any(t.strip() for t in texts):
            raise ValueError(
                "no text extracted from this file, and OCR found "
                "no text in its images either (OCR not available "
                "or the image is unreadable)"
            )
        return "\n".join(texts)


READERS = {
    ".txt": text_from_txt, ".docx": text_from_docx, ".pdf": text_from_pdf,
    ".png": text_from_image, ".jpg": text_from_image, ".jpeg": text_from_image,
}


def extract_file(path):
    path = Path(path)
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        raise ValueError(
            f"unsupported file type {path.suffix!r}; supported: {', '.join(sorted(READERS))}"
        )
    text = reader(path)
    if not text.strip():
        raise ValueError(
            "no text extracted from this file "
            "(a scanned / image-only PDF has no text layer)"
        )
    result = extract(text)
    result["file"] = str(path)
    result["text"] = text
    return result


def public_row(result):
    """Drop debug keys, keep v2 columns + derived booleans."""
    return {k: v for k, v in result.items() if not k.startswith("_") and k not in ("file", "text")}


def _to_csv_value(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return f"{v:.1f}" if v != int(v) else str(int(v))
    return v


def run_csv(csv_path, out_path):
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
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
    # Compare extracted vs ground truth per field. Empty ground truth
    # means "not applicable" (e.g. rata when 0 jobs): skip it.
    correct = {f: 0 for f in fields}
    compared = {f: 0 for f in fields}
    mismatches = {f: [] for f in fields}
    extracted_rows = []
    for r in rows:
        pred = extract(r["teks_cv"])
        out = {"cv_id": r.get("cv_id", "")}
        out.update({f: _to_csv_value(public_row(pred).get(f)) for f in fields})
        extracted_rows.append(out)
        for f in fields:
            truth = r.get(f, "")
            if truth == "":
                continue
            compared[f] += 1
            p = out[f]
            # Numeric compare as numbers, text as exact strings.
            # ketersediaan_teks is compared case-insensitively:
            # the ground truth capitalises it ("Full time, ...")
            # while the CV text is often lowercase.
            if f == "ketersediaan_teks":
                # Ground truth is the canonical (typo-fixed) wording,
                # while the CV text may say "bersdia". Compare after
                # the same typo normalisation the extractor uses.
                ok = normalise(str(p)) == normalise(str(truth))
            else:
                try:
                    ok = float(p) == float(truth)
                except (TypeError, ValueError):
                    ok = str(p) == str(truth)
            if ok:
                correct[f] += 1
            elif len(mismatches[f]) < 3:
                mismatches[f].append((r.get("cv_id", ""), truth, p))
    if out_path:
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["cv_id"] + fields)
            w.writeheader()
            w.writerows(extracted_rows)
        print(f"Wrote {out_path} ({len(extracted_rows)} rows)")
    print(f"\nExtractor vs cv_dummy_v2.csv ground truth ({len(rows)} rows)")
    print("Field accuracy = exact match, skipping rows where the")
    print("ground truth is blank (not applicable).")
    print(f"{'field':38} {'acc':>6}  n")
    total_c = total_n = 0
    for f in fields:
        n = compared[f]
        c = correct[f]
        total_c += c
        total_n += n
        print(f"{f:38} {c / n * 100:5.1f}%  {c}/{n}")
        for cv_id, truth, p in mismatches[f]:
            print(f"    e.g. {cv_id}: truth={truth!r} pred={p!r}")
    print(f"{'ALL FIELDS':38} {total_c / total_n * 100:5.1f}%  {total_c}/{total_n}")
    print("\nNotes: pengalaman_*_bulan and rata are None for year-only")
    print("dates (57 rows) because the months are not in the text;")
    print("those rows count as mismatches here, by design, rather")
    print("than as invented numbers. See the docstring.")
    return extracted_rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", nargs="?", help="CV file: .pdf, .txt or .docx")
    ap.add_argument("--csv", help="Run over a dummy CSV (teks_cv column) and report accuracy")
    ap.add_argument("--out", help="CSV to write when using --csv")
    ap.add_argument("--json", action="store_true", help="Print the result as JSON")
    args = ap.parse_args()

    if args.csv:
        run_csv(args.csv, args.out)
        return 0
    if not args.file:
        ap.print_help()
        return 0
    try:
        result = extract_file(args.file)
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        out = public_row(result)
        out["jobs"] = result["_jobs"]
        out["warnings"] = result["_warnings"]
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"file: {result['file']}")
        for k, v in public_row(result).items():
            print(f"  {k}: {v}")
        if result["_warnings"]:
            print("  warnings:")
            for w in result["_warnings"]:
                print(f"    - {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
