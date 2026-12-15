# Takoyaki Nusantara — CV Screening

```
takoyaki-project/
├── frontend/     React + Vite              http://localhost:5173
├── backend/      FastAPI + database        http://localhost:8000   (akun, riwayat, penyimpanan)
├── api/          API scoring (DS / AE)     http://localhost:8001   (model Random Forest)
├── run-dev.bat   Jalankan semuanya (Windows)
└── run-dev.sh    Jalankan semuanya (macOS / Linux)
```

Alur: browser → frontend → **backend** → API scoring. Backend menyimpan akun, hasil analisis, dan file CV ke database, jadi data tetap ada dan tiap akun punya riwayat sendiri.

## Kebutuhan
- Node.js 18+
- Python 3.10 sampai 3.13 (**bukan 3.14**, lihat `api/README.md`)

## Menjalankan
Untuk menjalankan di laptop lain, ikuti **`PANDUAN_LAPTOP_LAIN.md`** (persiapan Node.js dan Python, lalu klik dua kali `run-dev.bat`).

**Windows:** buka terminal di folder ini, lalu `.\run-dev.bat`. **macOS / Linux:** `./run-dev.sh`

Tiga jendela terbuka dan semuanya harus tetap hidup. Instalasi pertama butuh beberapa menit. Tunggu sampai API scoring dan backend menampilkan `Uvicorn running`, lalu buka http://localhost:5173, klik **Daftar**, dan masuk.

## Mencoba
1. Dashboard: panel **Status API** harus "Terhubung" dan menampilkan "Database: ok".
2. **Masukan PDF**: unggah CV (contoh di `api/samples/`).
3. **Riwayat**: hasil tersimpan. Logout, login lagi, datanya tetap ada.
3b. **Pengaturan**: ubah kriteria owner (syarat wajib, bobot, ambang), lalu klik *Terapkan dan urutkan*. Peringkat dihitung ulang seketika tanpa membaca CV lagi (endpoint `/rank`). Kriteria tersimpan per akun.
4. Daftar akun kedua (browser lain atau jendela samaran): riwayatnya kosong, karena data tiap akun terpisah.

## Agar orang lain bisa memakai
Panduan lengkap langkah demi langkah (GitHub, Supabase, Render, Vercel) ada di **`PANDUAN_DEPLOY.md`**.

- **Satu Wi-Fi (demo):** di folder `frontend` jalankan `npm run dev:lan`, lalu bagikan `http://IP-LAPTOPMU:5173`. Laptopmu harus menyala dan ketiga jendela hidup. Izinkan akses di Windows Firewall kalau diminta.
- **Link publik sementara (gratis, tanpa kartu):** ikuti `PANDUAN_BAGIKAN_LINK.md` dan jalankan `bagikan-link.bat`.
- **Online sepanjang waktu:** frontend di Vercel, backend + API scoring di Render (lewat `Dockerfile`), database dan file CV di Supabase. Ikuti `PANDUAN_DEPLOY.md`.

## Opsional
- **OCR** untuk PDF scan dan gambar: aktifkan venv di `api/`, lalu `pip install rapidocr-onnxruntime`.
- **Metode LLM:** salin `api\.env.example` menjadi `api\.env` (nama persis `.env`, bukan `.env.txt`), isi `OPENROUTER_API_KEY=kunci-kamu`, lalu jalankan ulang `run-dev.bat`. `run-dev.bat` memuat file itu otomatis. Di halaman hasil, penanda **LLM** berarti CV benar-benar dibaca LLM, sedangkan **Aturan (LLM gagal)** berarti LLM gagal dan dialihkan ke aturan. Jangan membagikan atau meng-commit file `.env`.

## Memperbarui API dari GitHub
Folder `api/` adalah salinan dari repo `CV-assistant`. Kalau temanmu memperbarui kodenya, ganti isi folder itu. Backend dan frontend tidak perlu diubah selama endpoint `/health` dan `/score-batch` tetap sama.

## Tampilan
Tema merah gelap dengan motif awan Jepang. Sidebar berupa laci: tombol ☰ di pojok kanan atas header membukanya, layar belakang menggelap, dan sidebar menutup sendiri setelah memilih menu. Menu: Dashboard, Masukan PDF, Riwayat, Pengaturan, dan Logout.
