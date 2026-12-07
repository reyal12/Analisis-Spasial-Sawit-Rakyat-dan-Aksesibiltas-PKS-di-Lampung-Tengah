# WebGIS Sawit Rakyat dan Aksesibilitas PKS di Lampung Tengah

Dashboard WebGIS untuk memetakan dan menganalisis sebaran perkebunan sawit rakyat serta aksesibilitas Pabrik Kelapa Sawit (PKS) di Kabupaten Lampung Tengah. Data kecamatan (atribut dan geometri GeoJSON) disimpan secara dinamis di **Supabase (PostgreSQL)** dan disajikan melalui REST API Express.

## Fitur Utama

- **Peta Interaktif (Leaflet):** Menampilkan layer batas kabupaten, sebaran kecamatan berdasarkan aksesibilitas, lokasi PKS (termasuk digitasi manual PKS), area layanan (*service area*), dan jaringan rute.
- **KPI, Grafik, Tabel & Ekspor CSV:** Ringkasan luas sawit rakyat, jumlah PKS, rata-rata jarak ke PKS, persentase keterjangkauan ≤ 50 km, filter dinamis (kecamatan, kelas aksesibilitas, prioritas), pengurutan tabel, dan unduh CSV.
- **Query Spasial & Atribut:** Query berdasarkan atribut kecamatan, radius/buffer dari PKS, PKS terdekat, prioritas penanganan, serta query titik langsung dengan klik pada peta.
- **CRUD Data Kecamatan:** Tambah, ubah, dan hapus data beserta geometri GeoJSON kecamatan melalui antarmuka web yang langsung tersimpan ke Supabase.

## Teknologi

- **Backend:** Node.js, Express, `@supabase/supabase-js`, `dotenv`
- **Database:** Supabase (PostgreSQL)
- **Frontend:** HTML, CSS, JavaScript (pola MVC), Leaflet
- **Deployment:** Vercel (`vercel.json` + `api/index.js`)

## Struktur Proyek

```text
├── api/
│   └── index.js                 # Entrypoint serverless function untuk Vercel
├── controllers/
│   └── webgisController.js      # Controller frontend (koordinasi model, view, API)
├── db/
│   └── schema.sql               # Skema tabel PostgreSQL & hak akses untuk Supabase
├── models/
│   ├── data_layers.js           # Dataset sumber (kabupaten, PKS, rute, service area, kecamatan awal)
│   └── webgisModel.js           # State & logika analisis spasial/atribut frontend
├── scripts/
│   └── import-kecamatan.js      # Skrip impor awal 28 data kecamatan ke Supabase
├── server/
│   ├── controllers/
│   │   └── kecamatanController.js
│   ├── models/
│   │   └── kecamatanModel.js
│   ├── routes/
│   │   └── kecamatanRoutes.js
│   ├── db.js                    # Client koneksi Supabase
│   └── sourceData.js            # Loader dataset statis dari models/data_layers.js
├── services/
│   └── webgisApi.js             # Klien HTTP frontend ke endpoint /api
├── views/
│   ├── css/styles.css
│   ├── chartView.js
│   ├── mapView.js
│   └── tableView.js
├── .env.example
├── index.html
├── package.json
├── server.js                    # Server Express utama
└── vercel.json                  # Konfigurasi rewrite & function Vercel
```

## Persyaratan

- Node.js 18 atau lebih baru
- Akun dan proyek **Supabase**

## Menjalankan Secara Lokal

1. **Siapkan tabel di Supabase**
   - Buka **Supabase Dashboard → SQL Editor → New query**.
   - Salin dan jalankan seluruh isi file [`db/schema.sql`](db/schema.sql) untuk membuat tabel `kecamatan_features` serta mengatur hak akses role API.

2. **Konfigurasi Environment Variables**
   - Salin `.env.example` menjadi `.env`:
     ```sh
     cp .env.example .env
     ```
   - Isi kredensial dari **Supabase Dashboard → Settings → Data API** dan **API Keys**:
     ```env
     SUPABASE_URL=https://<project-ref>.supabase.co
     SUPABASE_SERVICE_ROLE_KEY=sb_secret_...
     PORT=3000
     ```
     *(Pastikan `SUPABASE_URL` tidak menyertakan `/rest/v1/` di belakangnya).*

3. **Pasang dependensi dan impor data awal kecamatan**
   ```sh
   npm install
   npm run import:data
   ```
   *(Di PowerShell Windows jika `npm` terblokir execution policy, gunakan `npm.cmd install` dan `npm.cmd run import:data`).*
   Impor hanya berjalan jika tabel `kecamatan_features` masih kosong agar data yang sudah dikelola tidak tertimpa.

4. **Jalankan server**
   ```sh
   npm start
   ```
   *(Atau `node server.js`).* Lalu buka `http://localhost:3000`.

## Deploy ke Vercel

1. Push seluruh kode proyek ke repository GitHub (pastikan `.env` tidak ikut ter-commit).
2. Buat project baru di Vercel dan hubungkan ke repository GitHub tersebut:
   - **Root Directory:** `./`
   - **Application Preset:** `Other`
3. Tambahkan **Environment Variables** di pengaturan project Vercel:
   - `SUPABASE_URL`
   - `SUPABASE_SERVICE_ROLE_KEY`
4. Klik **Deploy** (atau **Redeploy** jika mengubah Environment Variables setelah deploy pertama).

## Endpoint API

| Method | Endpoint | Keterangan |
| :--- | :--- | :--- |
| `GET` | `/api/layers` | Mengambil layer konteks peta (`kabupaten`, `serviceArea`, `rute`, `pks`, dan ringkasan statistik) |
| `GET` | `/api/kecamatan` | Mengambil seluruh fitur kecamatan dalam format GeoJSON `FeatureCollection` dari Supabase |
| `POST` | `/api/kecamatan` | Menambahkan data dan geometri kecamatan baru |
| `PUT` | `/api/kecamatan/:id` | Memperbarui data dan geometri kecamatan berdasarkan ID |
| `DELETE` | `/api/kecamatan/:id` | Menghapus data kecamatan berdasarkan ID |

## Format Geometri (Tambah / Ubah Kecamatan)

Nama kecamatan (`NAME_3`) harus unik. Geometri harus berupa objek `geometry` GeoJSON yang valid dengan sistem koordinat longitude/latitude WGS 84, contohnya:

```json
{
  "type": "Polygon",
  "coordinates": [[[105.0, -5.0], [105.1, -5.0], [105.1, -5.1], [105.0, -5.0]]]
}
```
