# Catatan perubahan di api.py (untuk pembuat API)

Satu perubahan kecil dan additif di `_score_file()`. Field lama (`file`, `nama`, `pred_label`, `score`, `features`, `source`, `warnings`, dst.) tidak berubah, jadi klien lama tetap jalan.

Ditambahkan dua field baru pada respons `/score` dan `/score-batch`:

- `detail`: apa yang terbaca dari CV
  `{kecamatan, jenjang_pendidikan, status_kuliah, ketersediaan_teks, jobs: [{line, months, category, current, weak}], skills}`
  (`skills` hanya ada pada metode llm, diambil dari `_llm_raw`)
- `usage`: hanya pada metode llm, diambil dari `_usage`
  `{model, prompt_tokens, completion_tokens, cost_usd, cost_estimated}`

Alasan: frontend ingin menampilkan hasil bacaan LLM dan biayanya. Sebelumnya `_llm_raw`, `_jobs`, dan `_usage` dibuang oleh `_score_file`.

Catatan lain: `extract_cv_openrouter.py` hanya membaca kunci dari variabel lingkungan `OPENROUTER_API_KEY`. File `.env` tidak dibaca otomatis oleh kode. Di proyek ini `run-dev.bat` memuat isi `api\.env` ke lingkungan sebelum menjalankan API.
