# Backend

FastAPI + SQLAlchemy. Mengurus akun, menyimpan hasil analisis CV ke database, dan meneruskan file ke API scoring milik DS / AE (folder `api/`). Backend tidak menyentuh model.

```
Frontend (5173) → Backend (8000) → API scoring (8001, hanya lokal)
                       ↓
                    Database + folder uploads/
```

## Menjalankan sendiri
```
py -3.12 -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # macOS/Linux: cp .env.example .env
uvicorn app.main:app --port 8000
```
Dokumentasi interaktif: http://localhost:8000/docs

## Endpoint
| Method | Path | Keterangan |
|---|---|---|
| POST | `/auth/register` | `{name, email, password}` (kata sandi minimal 8 karakter) |
| POST | `/auth/login` | `{email, password}` -> `{token, user}` |
| GET | `/health` | status database dan API scoring (publik) |
| POST | `/analyze?method=rules\|llm` | upload 1 atau banyak file (field `files`), hasil disimpan |
| POST | `/rank` | hitung ulang peringkat dengan kriteria owner (skor hibrida), tanpa membaca ulang CV. `{kriteria, simpan}` |
| GET | `/criteria` | kriteria owner yang tersimpan milik user (atau `null`) |
| GET | `/results` | riwayat milik user yang login |
| GET | `/results/{id}/file` | unduh CV asli |
| DELETE | `/results/{id}` | hapus satu |
| DELETE | `/results` | hapus semua milik user |

Semua endpoint selain `/health`, `/auth/register`, dan `/auth/login` butuh header `Authorization: Bearer <token>`. Data tiap user terpisah: user lain tidak bisa membaca atau menghapusnya.

## Tabel
- `users`: id, name, email, password_hash, created_at
- `owner_criteria`: kriteria penilaian tersimpan per user
- `cv_results`: satu baris per CV (user_id, nama file, lokasi file di server, hasil: label, skor, peluang, 15 fitur, peringatan, error, metode, waktu)

Tabel dibuat otomatis saat server start.

## Pindah ke PostgreSQL
```
pip install "psycopg[binary]"
# .env
DATABASE_URL=postgresql+psycopg://user:password@host:5432/namadb
```
Layanan seperti Neon atau Supabase memberi `DATABASE_URL` siap pakai. Untuk jangka panjang, pakai Alembic agar perubahan tabel tercatat.

## Sebelum dipakai di server sungguhan
- Ganti `JWT_SECRET` di `.env` (jangan memakai nilai bawaan dan jangan di-commit).
- Isi `CORS_ORIGINS` dengan alamat frontend yang sebenarnya.
- Jangan buka port API scoring (8001) ke internet. Hanya backend yang perlu menjangkaunya.
- Pasang HTTPS. File CV berisi data pribadi: batasi siapa yang boleh mengakses server, dan pikirkan berapa lama data disimpan.
- File CV disimpan di folder `uploads/`. Di hosting yang menghapus disk setiap deploy ulang, pakai penyimpanan terpisah (S3, Cloudflare R2, atau Supabase Storage).
