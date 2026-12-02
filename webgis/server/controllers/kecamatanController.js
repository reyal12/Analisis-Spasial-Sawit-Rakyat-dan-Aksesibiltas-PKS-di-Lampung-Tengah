const Kecamatan = require('../models/kecamatanModel');

const allowedGeometryTypes = new Set([
  'Point',
  'MultiPoint',
  'LineString',
  'MultiLineString',
  'Polygon',
  'MultiPolygon',
  'GeometryCollection'
]);
const numericProperties = [
  'sawit_rakyat_ha',
  'sawit_industri_ha',
  'jarak_pks_km',
  'waktu_menit',
  'jml_pks_50km'
];

function isPosition(value) {
  return Array.isArray(value) &&
    value.length >= 2 &&
    value.every(coordinate => typeof coordinate === 'number' && Number.isFinite(coordinate)) &&
    value[0] >= -180 && value[0] <= 180 &&
    value[1] >= -90 && value[1] <= 90;
}

function isLineString(coordinates) {
  return Array.isArray(coordinates) && coordinates.length >= 2 && coordinates.every(isPosition);
}

function isPolygon(coordinates) {
  return Array.isArray(coordinates) &&
    coordinates.length > 0 &&
    coordinates.every(ring =>
      Array.isArray(ring) &&
      ring.length >= 4 &&
      ring.every(isPosition) &&
      ring[0][0] === ring[ring.length - 1][0] &&
      ring[0][1] === ring[ring.length - 1][1]
    );
}

function isValidGeometry(geometry) {
  if (!geometry || !allowedGeometryTypes.has(geometry.type)) return false;
  switch (geometry.type) {
    case 'Point':
      return isPosition(geometry.coordinates);
    case 'MultiPoint':
      return Array.isArray(geometry.coordinates) &&
        geometry.coordinates.length > 0 &&
        geometry.coordinates.every(isPosition);
    case 'LineString':
      return isLineString(geometry.coordinates);
    case 'MultiLineString':
      return Array.isArray(geometry.coordinates) &&
        geometry.coordinates.length > 0 &&
        geometry.coordinates.every(isLineString);
    case 'Polygon':
      return isPolygon(geometry.coordinates);
    case 'MultiPolygon':
      return Array.isArray(geometry.coordinates) &&
        geometry.coordinates.length > 0 &&
        geometry.coordinates.every(isPolygon);
    case 'GeometryCollection':
      return Array.isArray(geometry.geometries) &&
        geometry.geometries.every(isValidGeometry);
    default:
      return false;
  }
}

function validateFeature(feature) {
  if (!feature || feature.type !== 'Feature' || !feature.properties || typeof feature.properties !== 'object') {
    return 'Data harus berupa GeoJSON Feature dengan properties.';
  }

  const { NAME_3: name } = feature.properties;
  if (typeof name !== 'string' || !name.trim() || name.trim().length > 120) {
    return 'Nama kecamatan wajib diisi dan maksimal 120 karakter.';
  }

  if (!isValidGeometry(feature.geometry)) {
    return 'Geometri GeoJSON tidak valid. Gunakan koordinat longitude/latitude WGS 84.';
  }

  for (const key of numericProperties) {
    const value = feature.properties[key];
    if (value !== undefined && (value === '' || !Number.isFinite(Number(value)) || Number(value) < 0)) {
      return `${key} harus berupa angka nol atau lebih.`;
    }
  }
  return null;
}

function handleDatabaseError(error, res, next, duplicateMessage) {
  if (error.code === 'ER_DUP_ENTRY') {
    return res.status(409).json({ error: duplicateMessage });
  }
  return next(error);
}

async function list(req, res, next) {
  try {
    res.json({ type: 'FeatureCollection', features: await Kecamatan.findAll() });
  } catch (error) {
    next(error);
  }
}

async function create(req, res, next) {
  const validationError = validateFeature(req.body);
  if (validationError) return res.status(400).json({ error: validationError });

  try {
    const properties = { ...req.body.properties, NAME_3: req.body.properties.NAME_3.trim() };
    res.status(201).json(await Kecamatan.create(properties, req.body.geometry));
  } catch (error) {
    handleDatabaseError(error, res, next, 'Nama kecamatan tersebut sudah ada.');
  }
}

async function update(req, res, next) {
  const validationError = validateFeature(req.body);
  if (validationError) return res.status(400).json({ error: validationError });

  try {
    const properties = { ...req.body.properties, NAME_3: req.body.properties.NAME_3.trim() };
    const feature = await Kecamatan.update(req.params.id, properties, req.body.geometry);
    if (!feature) return res.status(404).json({ error: 'Data kecamatan tidak ditemukan.' });
    res.json(feature);
  } catch (error) {
    handleDatabaseError(error, res, next, 'Nama kecamatan tersebut sudah digunakan.');
  }
}

async function remove(req, res, next) {
  try {
    const removed = await Kecamatan.remove(req.params.id);
    if (!removed) return res.status(404).json({ error: 'Data kecamatan tidak ditemukan.' });
    res.status(204).end();
  } catch (error) {
    next(error);
  }
}

module.exports = { list, create, update, remove };
