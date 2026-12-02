require('dotenv').config();

const pool = require('../webgis/server/db');
const loadSourceData = require('../webgis/server/sourceData');

async function main() {
  const dataset = loadSourceData();
  const features = dataset.kecamatan && dataset.kecamatan.features;
  if (!Array.isArray(features) || features.length === 0) {
    throw new Error('GeoJSON kecamatan kosong atau tidak valid.');
  }

  const connection = await pool.getConnection();
  try {
    await connection.beginTransaction();
    const [[count]] = await connection.query('SELECT COUNT(*) AS total FROM kecamatan_features');
    if (count.total > 0) {
      throw new Error('Tabel kecamatan_features sudah berisi data; impor awal dibatalkan agar data tidak tertimpa.');
    }

    for (const feature of features) {
      const name = feature.properties && feature.properties.NAME_3;
      if (!name || !feature.geometry) throw new Error('Ada feature tanpa nama kecamatan atau geometri.');
      await connection.execute(
        'INSERT INTO kecamatan_features (kecamatan_name, properties, geometry) VALUES (?, ?, ?)',
        [name, JSON.stringify(feature.properties), JSON.stringify(feature.geometry)]
      );
    }
    await connection.commit();
    console.log(`${features.length} feature kecamatan berhasil diimpor ke MySQL.`);
  } catch (error) {
    await connection.rollback();
    throw error;
  } finally {
    connection.release();
    await pool.end();
  }
}

main().catch(error => {
  console.error('Impor data gagal:', error.message);
  process.exitCode = 1;
});
