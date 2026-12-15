#!/usr/bin/env bash
# Menjalankan API scoring (8001), backend (8000), dan frontend (5173). Berhenti dengan Ctrl+C.
cd "$(dirname "$0")"

command -v node >/dev/null 2>&1 || { echo "[GAGAL] Node.js belum terpasang. Pasang versi LTS dari https://nodejs.org"; exit 1; }

PY=""
for v in python3.12 python3.13 python3.11 python3.10; do
  if command -v "$v" >/dev/null 2>&1; then PY="$v"; break; fi
done
[ -n "$PY" ] || { echo "[GAGAL] Butuh Python 3.10 sampai 3.13 (bukan 3.14 ke atas). Pasang Python 3.12."; exit 1; }
echo "[OK] Node.js dan $PY ditemukan."

[ -f backend/.env ] || "$PY" -c "import secrets,pathlib;t=pathlib.Path('backend/.env.example').read_text(encoding='utf-8').replace('ganti-dengan-string-acak-panjang',secrets.token_hex(32));pathlib.Path('backend/.env').write_text(t,encoding='utf-8')"
[ -f frontend/.env ] || cp frontend/.env.example frontend/.env

# Kunci LLM (opsional) dari api/.env
if [ -f api/.env ]; then set -a; . api/.env; set +a; echo "[OK] api/.env dibaca."; fi

trap 'kill 0' EXIT

(
  cd api
  [ -d venv ] || "$PY" -m venv venv
  . venv/bin/activate
  pip install -q -r requirements.txt
  uvicorn api:app --port 8001
) &

(
  cd backend
  [ -d venv ] || "$PY" -m venv venv
  . venv/bin/activate
  pip install -q -r requirements.txt
  uvicorn app.main:app --port 8000
) &

(
  cd frontend
  npm install
  npm run dev
) &

wait
