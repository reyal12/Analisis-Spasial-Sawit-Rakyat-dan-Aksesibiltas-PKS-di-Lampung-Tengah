const pool = require('../db');

async function findAll() {
  const [rows] = await pool.query(
    'SELECT id, properties, geometry FROM kecamatan_features ORDER BY kecamatan_name'
  );
  return rows.map(row => ({
    type: 'Feature',
    id: row.id,
    properties: { ...row.properties, _id: row.id },
    geometry: row.geometry
  }));
}

async function create(properties, geometry) {
  const [result] = await pool.execute(
    'INSERT INTO kecamatan_features (kecamatan_name, properties, geometry) VALUES (?, ?, ?)',
    [properties.NAME_3, JSON.stringify(properties), JSON.stringify(geometry)]
  );
  return findById(result.insertId);
}

async function update(id, properties, geometry) {
  await pool.execute(
    'UPDATE kecamatan_features SET kecamatan_name = ?, properties = ?, geometry = ? WHERE id = ?',
    [properties.NAME_3, JSON.stringify(properties), JSON.stringify(geometry), id]
  );
  return findById(id);
}

async function remove(id) {
  const [result] = await pool.execute('DELETE FROM kecamatan_features WHERE id = ?', [id]);
  return result.affectedRows > 0;
}

async function findById(id) {
  const [rows] = await pool.execute(
    'SELECT id, properties, geometry FROM kecamatan_features WHERE id = ?',
    [id]
  );
  if (!rows.length) return null;
  const row = rows[0];
  return {
    type: 'Feature',
    id: row.id,
    properties: { ...row.properties, _id: row.id },
    geometry: row.geometry
  };
}

module.exports = { findAll, create, update, remove };
