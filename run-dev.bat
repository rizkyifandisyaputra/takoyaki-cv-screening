@echo off
setlocal
REM ============================================================
REM  Menjalankan Takoyaki CV Screening di laptop ini.
REM  Membuka 3 jendela: API scoring (8001), backend (8000), frontend (5173).
REM  Jangan klik di dalam jendela hitam saat berjalan (bisa menjeda program).
REM ============================================================
cd /d "%~dp0"
echo.
echo === Memeriksa persiapan ===

REM --- Node.js ---
where node >nul 2>&1
if errorlevel 1 (
  echo [GAGAL] Node.js belum terpasang.
  echo         Unduh versi LTS di https://nodejs.org, pasang, lalu jalankan file ini lagi.
  pause
  exit /b 1
)
echo [OK] Node.js terpasang.

REM --- Python 3.10 - 3.13 (BUKAN 3.14 ke atas) ---
set "PYCMD="
for %%V in (3.12 3.13 3.11 3.10) do (
  if not defined PYCMD (
    py -%%V --version >nul 2>&1 && set "PYCMD=py -%%V"
  )
)
if not defined PYCMD (
  echo [GAGAL] Python 3.10 sampai 3.13 tidak ditemukan.
  echo         Python 3.14 ke atas TIDAK cocok dengan model ini.
  echo         Pasang Python 3.12.10 dari https://www.python.org/downloads/windows/
  echo         ^(pilih "Windows installer 64-bit" dan centang "Add python.exe to PATH"^),
  echo         lalu jalankan file ini lagi.
  pause
  exit /b 1
)
echo [OK] Python ditemukan: %PYCMD%

REM --- Port harus kosong ---
for %%P in (8000 8001 5173) do (
  netstat -ano | findstr /R /C:":%%P .*LISTENING" >nul && (
    echo [GAGAL] Port %%P sedang dipakai. Kemungkinan aplikasi ini sudah berjalan.
    echo         Tutup jendela lama ^(API scoring, Backend, Frontend^) lalu jalankan lagi.
    pause
    exit /b 1
  )
)
echo [OK] Port 8000, 8001, dan 5173 kosong.

REM --- Berkas pengaturan dibuat otomatis kalau belum ada ---
if not exist backend\.env (
  %PYCMD% -c "import secrets,pathlib;t=pathlib.Path('backend/.env.example').read_text(encoding='utf-8').replace('ganti-dengan-string-acak-panjang',secrets.token_hex(32));pathlib.Path('backend/.env').write_text(t,encoding='utf-8')"
  echo [OK] backend\.env dibuat dengan kunci rahasia baru.
)
if not exist frontend\.env (
  copy /Y frontend\.env.example frontend\.env >nul
  echo [OK] frontend\.env dibuat.
)

REM --- Kunci LLM (opsional): dibaca dari api\.env, hanya untuk jendela API scoring ---
if exist api\.env.txt (
  echo [PERINGATAN] Ada file api\.env.txt. Nama yang benar adalah api\.env ^(tanpa .txt^).
)
if exist api\.env (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in ("api\.env") do set "%%A=%%B"
  echo [OK] api\.env dibaca ^(kunci LLM dipakai bila ada^).
)

echo.
echo === Menjalankan ===
echo Pertama kali: pemasangan paket butuh beberapa menit dan perlu internet.
echo Tunggu sampai ketiga jendela menampilkan "Uvicorn running" / "Local: http://localhost:5173".

start "CV API scoring" cmd /k "cd api && (if not exist venv (%PYCMD% -m venv venv)) && venv\Scripts\activate && pip install -r requirements.txt && uvicorn api:app --port 8001"

start "CV Backend" cmd /k "cd backend && (if not exist venv (%PYCMD% -m venv venv)) && venv\Scripts\activate && pip install -r requirements.txt && uvicorn app.main:app --port 8000"

start "CV Frontend" cmd /k "cd frontend && npm install && npm run dev"

echo.
echo Setelah siap, buka http://localhost:5173 di browser.
echo Untuk berhenti: tutup ketiga jendela hitam tadi.
echo.
pause
