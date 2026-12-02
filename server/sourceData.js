const fs = require('fs');
const path = require('path');

function loadSourceData() {
  const sourcePath = path.join(__dirname, '..', 'models', 'data_layers.js');
  const source = fs.readFileSync(sourcePath, 'utf8');
  const prefix = 'window.WEBGIS_DATA = ';
  const start = source.indexOf(prefix);
  if (start === -1) throw new Error('Deklarasi WEBGIS_DATA tidak ditemukan di data_layers.js.');

  return JSON.parse(source.slice(start + prefix.length).trim().replace(/;\s*$/, ''));
}

module.exports = loadSourceData;
