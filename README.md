# AI Prediktif: Rekomendasi Barang Serupa

Implementasi modul **Substitution Demand Predictor** untuk skenario toko swalayan, dengan fokus tepat pada **4 komponen inti**:
1. **Database (menggunakan dataset)** — SQLite (`data/store.db`) yang otomatis di-*seed* dari `data/products.csv` (200 produk swalayan Indonesia). Jumlah produk di SQLite otomatis diselaraskan dengan jumlah baris CSV saat aplikasi dijalankan.
2. **AI Rekomendasi** — `backend/recommender.py` menggunakan **TF-IDF + Cosine Similarity**, **Price Proximity**, dan perbandingan komposisi serta kedaluwarsa bila datanya tersedia.
3. **UI Katalog & Panel Rekomendasi AI** — Pencarian, filter kategori, urutan kedaluwarsa paling lama/terdekat, serta modal rincian sebelum memilih jumlah dan menambahkan barang ke keranjang.
4. **Keranjang Belanja** — Persisten di SQLite; jumlah dalam keranjang mengurangi stok tersedia di katalog dan statistik. Jika item diubah atau dihapus, stok tersedia dihitung kembali. Penambahan beberapa unit sekaligus dan rekomendasi AI otomatis untuk jumlah yang tidak terpenuhi juga didukung.

Tanpa dependensi eksternal (`pip install` tidak diperlukan) — cukup Python 3.10+.

## Cara Menjalankan

```powershell
python backend/app.py
```

Atau di Windows, klik dua kali `run.bat`.

Lalu buka browser di:
```
http://127.0.0.1:8000
```

## Membuat Aplikasi Windows (.exe)

Jalankan `build_exe.bat`. Script akan memasang PyInstaller bila belum tersedia dan menghasilkan:

```text
dist\MurahMurihMart.exe
```

Jalankan file tersebut untuk membuka katalog otomatis di browser. Jendela aplikasi harus tetap berjalan selama katalog digunakan; tekan `Ctrl+C` atau tutup jendela tersebut untuk menghentikan aplikasi. Database aplikasi executable disimpan di `%LOCALAPPDATA%\MurahMurihMart\data\store.db`, terpisah dari folder executable.

Jika jumlah produk di `data/products.csv` berubah, database otomatis diselaraskan saat aplikasi dimulai. Untuk memuat ulang seluruh isi setelah mengubah data tetapi jumlah baris tetap sama, jalankan dengan flag `--reseed`:
```powershell
python backend/app.py --reseed
```

### Komposisi dan Kedaluwarsa Produk

Dataset menyertakan kolom `komposisi`, `tanggal_kedaluwarsa` (format `YYYY-MM-DD`), dan `kedaluwarsa_simulasi`. Tanggal di dataset saat ini adalah **data contoh untuk demonstrasi, bukan tanggal aktual batch barang**; katalog memberi keterangan bahwa data tanggal adalah contoh. Katalog dapat diurutkan dari tanggal paling lama (terjauh) atau paling dekat, termasuk setelah pencarian produk. Untuk mengganti data contoh dengan data aktual, isi tanggal batch yang benar dan ubah `kedaluwarsa_simulasi` menjadi `0`.

Rekomendasi membandingkan komposisi dengan kemiripan token dan memberi nilai kedaluwarsa lebih tinggi kepada kandidat yang tanggalnya lebih jauh; kandidat bertanggal kedaluwarsa lampau tidak direkomendasikan. Setelah mengubah data CSV dengan jumlah baris yang sama, jalankan aplikasi dengan `--reseed` agar perubahan dimuat ke SQLite.

## Struktur Proyek

```text
ai-prediktif-rekomendasi/
├── backend/
│   ├── __init__.py
│   ├── app.py           # Server HTTP & REST API
│   ├── database.py      # SQLite + seeding dari dataset CSV + keranjang
│   └── recommender.py   # Model AI TF-IDF + Cosine Similarity + Price Proximity
├── data/
│   └── products.csv     # Dataset 200 produk toko swalayan
├── static/
│   ├── index.html       # Antarmuka katalog, modal AI, dan drawer keranjang
│   ├── styles.css       # Styling responsif tema biru (#00578A)
│   └── app.js           # Logika interaksi frontend
├── desktop.py           # Launcher aplikasi executable
├── build_exe.bat        # Build executable Windows
├── run.bat              # Shortcut menjalankan server di Windows
└── README.md
```

## Endpoint API

- `GET /api/products?q=&category=&out_of_stock=true&sort_by=expiry_latest` — daftar produk; `sort_by` menerima `expiry_latest` atau `expiry_soonest`
- `GET /api/categories` — daftar kategori dan jumlah produk habis
- `GET /api/recommend/{product_id}?top_k=5&content_weight=0.65&price_weight=0.35` — rekomendasi AI + metrik perbandingan AI vs Acak
- `GET /api/cart`, `POST /api/cart`, `PATCH /api/cart/{item_id}`, `DELETE /api/cart/{item_id}`, `DELETE /api/cart` — manajemen keranjang
