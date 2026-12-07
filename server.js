require('dotenv').config();

const express = require('express');
const path = require('path');
const loadSourceData = require('./server/sourceData');
const kecamatanRoutes = require('./server/routes/kecamatanRoutes');

const app = express();
const webgisPath = __dirname;
const sourceData = loadSourceData();

app.use(express.json({ limit: '2mb' }));
app.use('/api/kecamatan', kecamatanRoutes);

app.get('/api/layers', (req, res) => {
  res.json({
    kabupaten: sourceData.kabupaten,
    serviceArea: sourceData.service_area,
    rute: sourceData.rute,
    pks: sourceData.pks,
    stats: { jumlah_pks_dalam: sourceData.stats.jumlah_pks_dalam }
  });
});

app.use(express.static(webgisPath));

app.use('/api', (req, res) => {
  res.status(404).json({ error: 'Endpoint API tidak ditemukan.' });
});

app.use((error, req, res, next) => {
  console.error(error);
  if (res.headersSent) return next(error);
  res.status(500).json({ error: 'Terjadi kesalahan pada server.' });
});

const port = Number(process.env.PORT || 3000);
if (require.main === module) {
  app.listen(port, () => {
    console.log(`WebGIS berjalan di http://localhost:${port}`);
  });
}

module.exports = app;
