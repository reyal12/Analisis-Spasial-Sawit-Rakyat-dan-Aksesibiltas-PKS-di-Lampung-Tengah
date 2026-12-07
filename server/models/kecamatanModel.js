const getSupabaseClient = require('../db');

function toFeature(row) {
  return {
    type: 'Feature',
    id: row.id,
    properties: { ...row.properties, _id: row.id },
    geometry: row.geometry
  };
}

async function findAll() {
  const supabase = getSupabaseClient();
  const { data, error } = await supabase
    .from('kecamatan_features')
    .select('id, properties, geometry')
    .order('kecamatan_name', { ascending: true });

  if (error) throw error;
  return (data || []).map(toFeature);
}

async function create(properties, geometry) {
  const supabase = getSupabaseClient();
  const { data, error } = await supabase
    .from('kecamatan_features')
    .insert({
      kecamatan_name: properties.NAME_3,
      properties,
      geometry
    })
    .select('id, properties, geometry')
    .single();

  if (error) throw error;
  return toFeature(data);
}

async function update(id, properties, geometry) {
  const supabase = getSupabaseClient();
  const { data, error } = await supabase
    .from('kecamatan_features')
    .update({
      kecamatan_name: properties.NAME_3,
      properties,
      geometry,
      updated_at: new Date().toISOString()
    })
    .eq('id', id)
    .select('id, properties, geometry')
    .maybeSingle();

  if (error) throw error;
  return data ? toFeature(data) : null;
}

async function remove(id) {
  const supabase = getSupabaseClient();
  const { data, error } = await supabase
    .from('kecamatan_features')
    .delete()
    .eq('id', id)
    .select('id');

  if (error) throw error;
  return Array.isArray(data) && data.length > 0;
}

module.exports = { findAll, create, update, remove };
