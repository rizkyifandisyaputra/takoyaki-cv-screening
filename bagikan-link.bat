@echo off
setlocal
REM ============================================================
REM  Membagikan aplikasi lewat link publik SEMENTARA (gratis, tanpa kartu).
REM  Syarat: run-dev.bat sudah berjalan, dan cloudflared sudah terpasang.
REM  Link hanya hidup selama laptop ini menyala dan jendela ini terbuka.
REM ============================================================
cd /d "%~dp0"
echo.
echo === Membagikan aplikasi lewat link publik sementara ===

where cloudflared >nul 2>&1
if errorlevel 1 (
  echo [GAGAL] cloudflared belum terpasang.
  echo         Buka terminal baru dan jalankan:  winget install --id Cloudflare.cloudflared
  echo         Lalu TUTUP terminal itu, buka lagi, dan jalankan file ini lagi.
  pause
  exit /b 1
)
echo [OK] cloudflared terpasang.

curl -s -o nul http://127.0.0.1:8000/healthz
if errorlevel 1 (
  echo [GAGAL] Backend belum berjalan di port 8000.
  echo         Jalankan run-dev.bat dulu, tunggu semua jendela siap, lalu jalankan file ini lagi.
  pause
  exit /b 1
)
echo [OK] Backend berjalan.

echo.
echo Membangun tampilan ^(pertama kali bisa 1 sampai 2 menit^)...
pushd frontend
call npm install
if errorlevel 1 (
  echo [GAGAL] npm install gagal.
  popd
  pause
  exit /b 1
)
call npm run build
if errorlevel 1 (
  echo [GAGAL] Pembuatan tampilan gagal.
  popd
  pause
  exit /b 1
)
start "Frontend (untuk dibagikan)" cmd /k "npm run preview -- --host --port 4173"
popd

timeout /t 5 >nul
echo.
echo ============================================================
echo  Cari alamat yang berbentuk  https://xxxx.trycloudflare.com  di bawah ini.
echo  Itulah link yang dibagikan. Link berubah setiap kali file ini dijalankan.
echo  Berhenti: tutup jendela ini dan jendela "Frontend (untuk dibagikan)".
echo ============================================================
echo.
cloudflared tunnel --url http://127.0.0.1:4173
pause
