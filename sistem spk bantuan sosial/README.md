# SPK Bansos — Sistem Pendukung Keputusan Seleksi Penerima Bantuan Sosial

Aplikasi web berbasis **Python + Flask** (tanpa Streamlit) dengan SQLite, Jinja2, Bootstrap 5, dan Chart.js.
Mendukung metode **SAW, AHP, TOPSIS, SMART**, hard rule yang dapat dikonfigurasi, serta alokasi kuota
(Lolos Kuota / Cadangan / Gugur Hard Rule).

## Instalasi & Menjalankan

Prasyarat: Python 3.10+ dan koneksi internet (Bootstrap, ikon, dan Chart.js dimuat dari CDN).

```bash
cd spk_bansos
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Buka http://127.0.0.1:5000 lalu login dengan akun demo:

| Username | Password   |
|----------|------------|
| `admin`  | `admin123` |

Database SQLite dibuat otomatis di `instance/spk_bansos.db` beserta seed data
(1 akun admin, 60 calon penerima **fiktif**, hard rule default, kuota awal 20, bobot default, matriks AHP konsisten).

Reset ke kondisi awal: `flask --app app reset-db`

### Konfigurasi opsional (environment variable)

| Variabel | Fungsi |
|---|---|
| `SECRET_KEY` | **Wajib diganti** pada penggunaan nyata (kunci session) |
| `DATABASE_PATH` | Lokasi file SQLite |
| `COOKIE_SECURE=1` | Aktifkan bila dilayani lewat HTTPS |
| `HOST`, `PORT`, `FLASK_DEBUG` | Pengaturan server pengembangan |

Untuk produksi gunakan server WSGI, mis. `pip install gunicorn && gunicorn -w 2 app:app`.
**Segera ganti password admin** (ubah langsung di tabel `users` dengan hash baru, atau buat akun lewat seed).

## Alur Penggunaan

1. **Data Calon Penerima** — tambah/edit/hapus manual, atau **Impor** CSV/Excel (unduh template, laporan baris valid/gagal). Tabel punya pencarian, filter, sorting, paginasi.
2. **Konfigurasi SPK & Kuota**
   - *Hard Rule*: batas pendapatan, batas desil, aset terlarang, pekerjaan terlarang, umur min/maks — masing-masing bisa diaktifkan/dinonaktifkan.
   - *Kuota*: global atau per wilayah.
   - *Bobot & Sifat Kriteria*: bobot dalam % (otomatis dinormalisasi ke 100%), Benefit/Cost per kriteria.
   - *Matriks AHP*: perbandingan berpasangan skala Saaty, hitung λmax, CI, CR; hanya sah bila **CR ≤ 0,1**.
3. **Proses Perhitungan SPK** — pilih metode, jalankan. Alur: validasi data → hard rule → skor & ranking → kuota.
4. **Hasil Peringkat** — tabel lengkap + alasan gugur; ekspor **Excel / CSV / PDF**, atau **Cetak Laporan**.
5. **Riwayat** — setiap perhitungan tersimpan (metode, parameter, hasil) untuk audit.

## Struktur Proyek

```
spk_bansos/
├── app.py                 # Flask app, routing, autentikasi, CSRF
├── config.py              # Konfigurasi
├── requirements.txt
├── database/
│   ├── db.py              # Koneksi SQLite + skema
│   ├── repository.py      # Query/CRUD terpusat
│   └── seed.py            # Seed data awal
├── spk_methods/           # Satu modul per algoritma
│   ├── saw.py  ahp.py  topsis.py  smart.py  base.py  __init__.py (registry)
├── rules/
│   ├── criteria.py        # 10 kriteria, skoring kategorikal, kelengkapan data
│   ├── hard_rules.py      # Definisi & evaluasi hard rule + alasan gugur
│   └── validation.py      # Validasi input form/impor
├── services/
│   ├── processing.py      # Orkestrasi alur seleksi 4 tahap
│   ├── quota.py           # Alokasi kuota (global / per wilayah)
│   ├── io_service.py      # Impor/ekspor CSV & Excel, template
│   ├── reports.py         # Ekspor hasil CSV/Excel/PDF
│   └── utils.py
├── templates/             # base, login, dashboard, kandidat, konfigurasi, proses, hasil, dll.
└── static/ (css/app.css, js/app.js)
```

## Cara Skoring 10 Kriteria

Kriteria kategorikal dikonversi ke skor kerentanan 1–5 (makin tinggi = makin membutuhkan);
desil, jumlah tanggungan, dan pendapatan memakai nilai mentah sehingga sifat Benefit/Cost bermakna.

| Kriteria | Nilai | Default |
|---|---|---|
| Umur | skor berdasar kelompok umur (≥60 = 5 … <25 = 1) | Benefit |
| Pekerjaan | Tidak Bekerja 5 … PNS/TNI/Polri 1 | Benefit |
| Status perkawinan | Cerai Mati 5, Cerai Hidup 4, Menikah 3, Belum Menikah 2 | Benefit |
| Desil | 1–10 mentah | **Cost** |
| Kondisi rumah | Rusak Berat 5 … Permanen Baik 1 | Benefit |
| Jumlah tanggungan | mentah | Benefit |
| Pendapatan | Rp/bulan mentah | **Cost** |
| Pendidikan | Tidak Sekolah 5 … Diploma/Sarjana 1 | Benefit |
| Disabilitas | Tidak Ada 1, Ringan 3, Sedang 4, Berat 5 | Benefit |
| Aset | Tidak Ada 5 … Mobil/Tanah Luas 1 | Benefit |

Tabel skor dapat disesuaikan di `rules/criteria.py` tanpa menyentuh bagian lain.

## Catatan Metode

- **SAW**: benefit `x/max`, cost `min/x`, skor = Σ bobot × nilai normalisasi.
- **AHP**: bobot = eigenvector matriks berpasangan (power iteration); skor alternatif = sintesis terbobot nilai ternormalisasi. Ditolak bila CR > 0,1.
- **TOPSIS**: normalisasi vektor, solusi ideal +/−, skor = D⁻ / (D⁺ + D⁻).
- **SMART**: utilitas min–max 0–1, skor = Σ bobot × utilitas.
- Normalisasi dihitung **hanya atas calon yang lolos hard rule**. Urutan seri: skor → desil lebih kecil → pendapatan lebih kecil → ID.
- Calon dengan data tidak lengkap/tidak valid otomatis berstatus *Gugur* dengan alasan tercatat.

## Keamanan

Password di-hash (Werkzeug), session cookie HttpOnly + SameSite, proteksi CSRF pada semua form POST,
pembatasan percobaan login (5× gagal → kunci 5 menit per IP), validasi redirect `next`, query SQL berparameter,
batas ukuran upload 5 MB.
