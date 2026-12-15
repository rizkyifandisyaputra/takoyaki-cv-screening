# Takoyaki Nusantara — CV Screening (React)

Versi React dari proyek HTML/CSS/JS asli. Tampilan dan fitur sama, ditambah wajib login dan logout.

## Menjalankan
Butuh Node.js 18 atau lebih baru.
```
npm install
npm run dev
```
Buka http://localhost:5173. Kamu akan diarahkan ke halaman login. Belum punya akun? Klik **Daftar**, buat akun, lalu masuk dengan email dan kata sandi yang baru didaftarkan.

## Struktur
```
src/
├── main.jsx                  titik masuk, memasang router dan context
├── App.jsx                   daftar rute (login + halaman yang diproteksi)
├── assets/sidebar-bg.webp    motif awan (latar sidebar dan halaman login)
├── styles/
│   └── app.css               seluruh tema (merah gelap, sidebar laci)
├── services/
│   ├── api.js                fetch wrapper dan penyimpanan sesi
│   ├── authService.js        daftar dan login
│   └── cvService.js          panggilan ke backend (analisis, riwayat, unduh)
├── context/
│   ├── AuthContext.jsx       status login, login(), logout()
│   ├── ToastContext.jsx      notifikasi toast
│   └── ResultsContext.jsx    hasil analisis CV (dimuat dari backend)
├── components/
│   ├── ProtectedRoute.jsx    blokir halaman kalau belum login
│   ├── Sidebar.jsx           menu + tombol Logout
│   ├── Topbar.jsx
│   ├── ApiStatus.jsx         status API di dashboard
│   ├── ResultItem.jsx        satu baris hasil CV
│   ├── ResultDetail.jsx      detail: peluang, fitur, peringatan
│   └── LabelChip.jsx         label cocok / cukup / kurang
├── utils/                    format tampilan dan ekspor CSV
├── layouts/AppLayout.jsx     sidebar + topbar + isi halaman
└── pages/
    ├── Login.jsx
    ├── Register.jsx          halaman daftar akun
    ├── Dashboard.jsx
    ├── UploadPage.jsx        menu "Masukan PDF"
    ├── HistoryPage.jsx       menu "Riwayat"
    └── SettingsPage.jsx      menu "Pengaturan" (kriteria owner dan peringkat)
```

## Daftar, login, dan logout
- Halaman `/daftar`: nama lengkap, email, kata sandi (minimal 8 karakter), dan ulangi kata sandi. Setelah daftar kamu diarahkan ke login dan harus masuk dengan akun itu.
- Mode demo: akun disimpan di `localStorage` browser ini saja (kata sandi di-hash), jadi akun tidak terbawa ke browser atau komputer lain. Ini hanya untuk demo, bukan pengamanan sungguhan.
- Semua halaman selain `/login` hanya bisa dibuka setelah login. Kalau belum login, otomatis diarahkan ke halaman login.
- Sesi disimpan di `localStorage`, jadi refresh halaman tidak membuat keluar sendiri.
- Tombol Logout di sidebar menghapus sesi dan kembali ke halaman login.

## Menyambung ke backend
Frontend hanya berbicara dengan **backend** (folder `backend/`, port 8000) lewat `/api/...`, yang diteruskan Vite (lihat `vite.config.js`). Backend yang meneruskan file ke API scoring dan menyimpan semuanya ke database. Daftar endpoint ada di `src/services/cvService.js` dan `authService.js`.

- Daftar dan login sungguhan (`VITE_USE_MOCK=false`). Tiap akun hanya melihat CV miliknya sendiri.
- Hasil analisis, riwayat, dan file CV asli tersimpan di server, jadi tetap ada setelah logout atau ganti perangkat.
- **Pengaturan**: atur kriteria owner dan lihat peringkat hibrida (kriteria + model) yang dihitung ulang tanpa membaca CV lagi. Kriteria tersimpan per akun.
- Di Riwayat: cari, filter, urutkan, hapus, unduh `ranked.csv`, dan **Unduh CV asli** di tiap detail.

Untuk mengerjakan tampilan tanpa backend, set `VITE_USE_MOCK=true` (hanya login demo; analisis CV tetap butuh backend).

Agar orang lain di jaringan yang sama (satu Wi-Fi) bisa membuka aplikasi dari laptopmu: `npm run dev:lan`, lalu bagikan alamat `http://IP-LAPTOPMU:5173`.
