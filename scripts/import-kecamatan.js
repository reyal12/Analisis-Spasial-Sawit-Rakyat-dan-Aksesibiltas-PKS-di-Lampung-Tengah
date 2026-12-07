require('dotenv').config();

const getSupabaseClient = require('../server/db');
const loadSourceData = require('../server/sourceData');

async function main() {
  const dataset = loadSourceData();
  const features = dataset.kecamatan && dataset.kecamatan.features;
  if (!Array.isArray(features) || features.length === 0) {
    throw new Error('GeoJSON kecamatan kosong atau tidak valid.');
  }

  const supabase = getSupabaseClient();
  const { count, error: countError } = await supabase
    .from('kecamatan_features')
    .select('id', { count: 'exact', head: true });

  if (countError) throw new Error(countError.message || countError.hint || countError.code || 'Gagal memeriksa tabel kecamatan_features.');
  if (count > 0) {
    throw new Error('Tabel kecamatan_features sudah berisi data; impor awal dibatalkan agar data tidak tertimpa.');
  }

  const rows = features.map(feature => {
    const name = feature.properties && feature.properties.NAME_3;
    if (!name || !feature.geometry) {
      throw new Error('Ada feature tanpa nama kecamatan atau geometri.');
    }
    return {
      kecamatan_name: name,
      properties: feature.properties,
      geometry: feature.geometry
    };
  });

  const { error: insertError } = await supabase
    .from('kecamatan_features')
    .insert(rows);

  if (insertError) throw new Error(insertError.message);
  console.log(`${rows.length} feature kecamatan berhasil diimpor ke Supabase.`);
}

main().catch(error => {
  console.error('Impor data gagal:', error.message);
  process.exitCode = 1;
});
