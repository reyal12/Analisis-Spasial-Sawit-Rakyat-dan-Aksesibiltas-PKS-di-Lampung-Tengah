# WebGIS Sawit Rakyat dan Aksesibilitas PKS di Lampung Tengah

Dashboard WebGIS untuk melihat sebaran sawit rakyat dan aksesibilitas pabrik kelapa sawit di Kabupaten Lampung Tengah. Data kecamatan yang tampil pada peta dan tabel dibaca dari MySQL, bukan dari GeoJSON statis di browser.

## Fitur

- Peta Leaflet dengan layer batas kabupaten, aksesibilitas kecamatan, lokasi PKS, area layanan, dan rute.
- Filter kecamatan, kelas aksesibilitas, dan prioritas; tabel, KPI, dan grafik.
- Tambah, ubah, dan hapus fitur kecamatan melalui web. Perubahan disimpan ke MySQL dan langsung diperbarui pada peta, tabel, filter, KPI, dan grafik.
- Data kecamatan disimpan sebagai atribut JSON dan geometri GeoJSON dalam MySQL.

## Persyaratan

- Node.js 18 atau lebih baru
- MySQL 5.7.8 atau MySQL 8.0+

## Menjalankan aplikasi

1. Buat database dan tabel:

   ```sh
   mysql -u root -p < db/schema.sql
   ```

2. Salin `.env.example` menjadi `.env`, lalu sesuaikan `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, dan `DB_NAME` dengan konfigurasi MySQL lokal.

3. Pasang dependensi dan impor data awal kecamatan dari dataset yang sudah ada:

   ```sh
   npm install
   npm run import:data
   ```

   Impor hanya berjalan jika tabel `kecamatan_features` masih kosong, agar data hasil pengelolaan tidak tertimpa.

4. Jalankan aplikasi:

   ```sh
   npm start
   ```

5. Buka `http://localhost:3000`.

Untuk impor awal, `scripts/import-kecamatan.js` mengambil feature kecamatan dari `webgis/models/data_layers.js` satu kali. Setelah impor, aplikasi web membaca dan menyimpan data kecamatan melalui API MySQL; file tersebut tidak dimuat oleh browser. Layer konteks peta yang tidak dikelola melalui form (batas kabupaten, rute, area layanan, dan lokasi PKS) tetap memakai dataset sumber.

## Pengelolaan data dan geometri

Gunakan **Tambah Kecamatan** untuk membuat record baru, atau tombol **Ubah/Hapus** pada baris tabel. Nama kecamatan harus unik. Pada tambah/ubah, geometri harus berupa objek `geometry` GeoJSON yang valid dengan koordinat longitude/latitude WGS 84, misalnya:

```json
{
  "type": "Polygon",
  "coordinates": [[[105.0, -5.0], [105.1, -5.0], [105.1, -5.1], [105.0, -5.0]]]
}
```

API tersedia di `/api/kecamatan` (GET, POST) dan `/api/kecamatan/:id` (PUT, DELETE). Pembagian MVC backend berada pada `webgis/server/models`, `webgis/server/controllers`, dan `webgis/server/routes`; MVC frontend berada pada `webgis/models`, `webgis/views`, dan `webgis/controllers`.
