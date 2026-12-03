window.WebgisModel = (function () {
  let layers = {};
  let digitasiPks = { type: 'FeatureCollection', features: [] };
  let kecamatanFeatures = [];
  let filteredRows = [];
  let sortKey = 'sawit_rakyat_ha';
  let sortAsc = false;

  function isValidPointFeature(feature) {
    if (!feature || feature.type !== 'Feature' || !feature.geometry || feature.geometry.type !== 'Point') {
      return false;
    }
    const coords = feature.geometry.coordinates;
    if (!Array.isArray(coords) || coords.length < 2) return false;
    const [lng, lat] = coords;
    return typeof lng === 'number' && Number.isFinite(lng) && lng >= -180 && lng <= 180 &&
      typeof lat === 'number' && Number.isFinite(lat) && lat >= -90 && lat <= 90;
  }

  async function loadDigitasiPksLayer() {
    const url = 'models/digitasi_pks_tambahan.geojson';
    try {
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status} ${response.statusText}`);
      }
      const data = await response.json();
      if (!data || data.type !== 'FeatureCollection' || !Array.isArray(data.features)) {
        throw new Error('Struktur GeoJSON tidak valid: harus berupa FeatureCollection dengan array features.');
      }
      const validFeatures = data.features.filter(isValidPointFeature);
      if (validFeatures.length !== data.features.length) {
        console.error(
          `[WebgisModel] ${data.features.length - validFeatures.length} fitur pada ${url} dilewati karena geometri Point tidak valid.`
        );
      }
      digitasiPks = { type: 'FeatureCollection', features: validFeatures };
      return digitasiPks;
    } catch (error) {
      console.error(`[WebgisModel] Gagal memuat layer digitasi manual (${url}):`, error);
      digitasiPks = { type: 'FeatureCollection', features: [] };
      return digitasiPks;
    }
  }

  function getDigitasiPksLayer() {
    return digitasiPks;
  }

  function setInitialData(layerData, featureCollection) {
    layers = layerData;
    kecamatanFeatures = featureCollection.features;
  }

  function setKecamatanFeatures(featureCollection) {
    kecamatanFeatures = featureCollection.features;
  }

  function getKecamatanOptions() {
    return kecamatanFeatures.map(feature => ({
      kecamatan: feature.properties.NAME_3,
      sawit_rakyat_ha: Number(feature.properties.sawit_rakyat_ha) || 0
    })).sort((a, b) => a.kecamatan.localeCompare(b.kecamatan));
  }

  function getQueryOptions() {
    const pksFeatures = layers.pks && layers.pks.features ? layers.pks.features : [];
    return {
      kecamatan: getKecamatanOptions(),
      pks: pksFeatures.map(feature => feature.properties.mill_name)
        .filter(Boolean)
        .sort((a, b) => a.localeCompare(b))
    };
  }

  function getLayersData() {
    return {
      kabupaten: layers.kabupaten,
      serviceArea: layers.serviceArea,
      rute: layers.rute,
      pks: layers.pks
    };
  }

  function getFeatureById(id) {
    return kecamatanFeatures.find(feature => String(feature.properties._id) === String(id));
  }

  function rowsFromFeatures(features, overrides = {}) {
    return features.map(feature => {
      const properties = feature.properties;
      const extra = overrides[String(properties._id)] || {};
      return {
        id: properties._id,
        kecamatan: properties.NAME_3,
        sawit_rakyat_ha: Number(properties.sawit_rakyat_ha) || 0,
        jarak_pks_km: extra.jarak_pks_km ?? (Number(properties.jarak_pks_km) || 0),
        waktu_menit: Number(properties.waktu_menit) || 0,
        pks_terdekat: extra.pks_terdekat ?? properties.pks_terdekat ?? '',
        jml_pks_50km: extra.jml_pks_50km ?? (Number(properties.jml_pks_50km) || 0),
        aksesibilitas: properties.aksesibilitas || 'Rendah',
        prioritas: properties.prioritas || 'Non-Sentra'
      };
    });
  }

  function calculateKpis(rows) {
    const totalArea = rows.reduce((sum, row) => sum + row.sawit_rakyat_ha, 0);
    const productionCenters = rows.filter(row => row.sawit_rakyat_ha > 0);
    const averageDistance = productionCenters.length
      ? productionCenters.reduce((sum, row) => sum + row.jarak_pks_km, 0) / productionCenters.length
      : 0;
    const areaWithin50Km = rows
      .filter(row => row.jarak_pks_km <= 50)
      .reduce((sum, row) => sum + row.sawit_rakyat_ha, 0);

    return {
      totLuas: totalArea,
      jumlahPksDalam: layers.stats.jumlah_pks_dalam,
      avgJarak: averageDistance,
      pct50: totalArea > 0 ? (100 * areaWithin50Km) / totalArea : 0
    };
  }

  function getKpisForRows(rows) {
    return calculateKpis(rows);
  }

  function filterKecamatan({ kecamatan, aksesibilitas, prioritas }) {
    const features = kecamatanFeatures.filter(feature => {
      const properties = feature.properties;
      if (kecamatan !== 'ALL' && properties.NAME_3 !== kecamatan) return false;
      if (aksesibilitas !== 'ALL' && properties.aksesibilitas !== aksesibilitas) return false;
      if (prioritas !== 'ALL' && properties.prioritas !== prioritas) return false;
      return true;
    });

    filteredRows = rowsFromFeatures(features);

    return {
      features,
      kpis: calculateKpis(filteredRows)
    };
  }

  function toggleSort(key) {
    if (sortKey === key) sortAsc = !sortAsc;
    else {
      sortKey = key;
      sortAsc = false;
    }
  }

  function getSortedRows() {
    return [...filteredRows].sort((a, b) => {
      const valueA = a[sortKey];
      const valueB = b[sortKey];
      if (typeof valueA === 'number') return sortAsc ? valueA - valueB : valueB - valueA;
      return sortAsc
        ? String(valueA).localeCompare(String(valueB))
        : String(valueB).localeCompare(String(valueA));
    });
  }

  function getChartData(features = kecamatanFeatures, resultRows = []) {
    const resultRowsById = new Map(resultRows.map(row => [String(row.id), row]));
    const rows = features.map(feature => {
      const properties = feature.properties;
      const resultRow = resultRowsById.get(String(properties._id));
      return {
        kecamatan: properties.NAME_3,
        sawit_rakyat_ha: Number(properties.sawit_rakyat_ha) || 0,
        jarak_pks_km: resultRow
          ? resultRow.jarak_pks_km
          : (Number(properties.jarak_pks_km) || 0),
        aksesibilitas: properties.aksesibilitas
      };
    });
    const topLuas = [...rows].sort((a, b) => b.sawit_rakyat_ha - a.sawit_rakyat_ha).slice(0, 10);
    const topJarak = [...rows].sort((a, b) => b.jarak_pks_km - a.jarak_pks_km).slice(0, 10);
    const sumByAccess = level =>
      rows.filter(row => row.aksesibilitas === level).reduce((sum, row) => sum + row.sawit_rakyat_ha, 0);

    return {
      topLuas,
      topJarak,
      proporsi: [sumByAccess('Tinggi'), sumByAccess('Sedang'), sumByAccess('Rendah')]
    };
  }

  function queryByAttributes(aksesibilitas, minimumArea) {
    if (!['ALL', 'Tinggi', 'Sedang', 'Rendah'].includes(aksesibilitas)) {
      throw new Error('Pilih kelas aksesibilitas yang valid.');
    }
    if (minimumArea !== null && (!Number.isFinite(minimumArea) || minimumArea < 0)) {
      throw new Error('Luas minimum harus berupa angka nol atau lebih.');
    }
    const features = kecamatanFeatures.filter(feature => {
      const properties = feature.properties;
      return (aksesibilitas === 'ALL' || properties.aksesibilitas === aksesibilitas) &&
        (minimumArea === null || Number(properties.sawit_rakyat_ha) >= minimumArea);
    });
    return buildQueryResult('Query atribut kecamatan', features);
  }

  function requireTurf() {
    if (!window.turf) throw new Error('Pustaka analisis spasial tidak berhasil dimuat. Muat ulang halaman dan coba lagi.');
    return window.turf;
  }

  function getPksFeatures() {
    return layers.pks && layers.pks.features ? layers.pks.features : [];
  }

  function getPksByName(name) {
    return getPksFeatures().find(feature => feature.properties.mill_name === name);
  }

  function getNearestPks(point) {
    const turf = requireTurf();
    const pksFeatures = getPksFeatures();
    if (!pksFeatures.length) throw new Error('Data lokasi PKS tidak tersedia.');
    return pksFeatures.reduce((nearest, feature) => {
      const distance = turf.distance(point, feature, { units: 'kilometers' });
      return !nearest || distance < nearest.distance
        ? { feature, distance }
        : nearest;
    }, null);
  }

  function countPksWithin(point, radiusKm) {
    const turf = requireTurf();
    return getPksFeatures().filter(feature =>
      turf.distance(point, feature, { units: 'kilometers' }) <= radiusKm
    ).length;
  }

  function buildQueryResult(title, features, options = {}) {
    const rows = rowsFromFeatures(features, options.rowOverrides);
    const kpis = calculateKpis(rows);
    return {
      title,
      features,
      rows,
      summary: {
        jumlahKecamatan: features.length,
        totalLuas: kpis.totLuas,
        rataJarak: kpis.avgJarak,
        pct50: kpis.pct50
      },
      message: features.length ? '' : (options.emptyMessage || 'Tidak ada kecamatan yang cocok dengan query.')
    };
  }

  function queryRadius(millName, radiusKm) {
    const turf = requireTurf();
    const allowedRadii = [25, 50, 75];
    if (!allowedRadii.includes(radiusKm)) throw new Error('Radius harus 25, 50, atau 75 km.');
    const mill = getPksByName(millName);
    if (!mill) throw new Error('PKS yang dipilih tidak ditemukan.');
    const buffer = turf.circle(mill.geometry.coordinates, radiusKm, {
      steps: 64,
      units: 'kilometers'
    });
    const features = kecamatanFeatures.filter(feature => turf.booleanIntersects(feature, buffer));
    return {
      ...buildQueryResult(`Kecamatan dalam radius ${radiusKm} km dari ${millName}`, features),
      overlayGeometry: buffer.geometry
    };
  }

  function queryNearest(kecamatanName) {
    const turf = requireTurf();
    const feature = kecamatanFeatures.find(item => item.properties.NAME_3 === kecamatanName);
    if (!feature) throw new Error('Kecamatan yang dipilih tidak ditemukan.');
    const representativePoint = turf.pointOnFeature(feature);
    const nearest = getNearestPks(representativePoint);
    const overrides = {
      [String(feature.properties._id)]: {
        jarak_pks_km: nearest.distance,
        pks_terdekat: nearest.feature.properties.mill_name,
        jml_pks_50km: countPksWithin(representativePoint, 50)
      }
    };
    return {
      ...buildQueryResult(
        `PKS terdekat untuk ${kecamatanName}`,
        [feature],
        { rowOverrides: overrides }
      ),
      nearestPks: nearest.feature
    };
  }

  function queryPoint(latitude, longitude) {
    if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90 ||
        !Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
      throw new Error('Koordinat titik pada peta tidak valid.');
    }
    const turf = requireTurf();
    const point = turf.point([longitude, latitude]);
    const feature = kecamatanFeatures.find(item => turf.booleanPointInPolygon(point, item));
    const result = {
      ...buildQueryResult(
        'Query titik peta',
        feature ? [feature] : [],
        { emptyMessage: 'Titik yang dipilih berada di luar semua poligon kecamatan.' }
      ),
      clickedPoint: point.geometry
    };
    if (!feature) return result;

    const nearest = getNearestPks(point);
    const overrides = {
      [String(feature.properties._id)]: {
        jarak_pks_km: nearest.distance,
        pks_terdekat: nearest.feature.properties.mill_name,
        jml_pks_50km: countPksWithin(point, 50)
      }
    };
    return {
      ...buildQueryResult(
        'Query titik peta',
        [feature],
        { rowOverrides: overrides }
      ),
      clickedPoint: point.geometry,
      nearestPks: nearest.feature
    };
  }

  function queryPriority(minimumArea) {
    if (!Number.isFinite(minimumArea) || minimumArea < 0) {
      throw new Error('Ambang luas harus berupa angka nol atau lebih.');
    }
    const features = kecamatanFeatures.filter(feature => {
      const properties = feature.properties;
      return Number(properties.sawit_rakyat_ha) > minimumArea &&
        (properties.aksesibilitas === 'Rendah' || Number(properties.jml_pks_50km) <= 1);
    });
    return buildQueryResult('Query prioritas intervensi', features);
  }

  function buildCsvContent() {
    const headers = [
      'Kecamatan', 'Sawit_Rakyat_ha', 'Jarak_PKS_km', 'Waktu_menit',
      'PKS_Terdekat', 'Jml_PKS_50km', 'Aksesibilitas', 'Prioritas'
    ];
    const escapeCsv = value => `"${String(value ?? '').replace(/"/g, '""')}"`;
    const lines = [headers.join(',')];
    filteredRows.forEach(row => {
      lines.push([
        row.kecamatan,
        row.sawit_rakyat_ha,
        row.jarak_pks_km,
        row.waktu_menit,
        escapeCsv(row.pks_terdekat),
        row.jml_pks_50km,
        escapeCsv(row.aksesibilitas),
        escapeCsv(row.prioritas)
      ].join(','));
    });
    return lines.join('\n');
  }

  return {
    setInitialData,
    setKecamatanFeatures,
    loadDigitasiPksLayer,
    getDigitasiPksLayer,
    getKecamatanOptions,
    getQueryOptions,
    getLayersData,
    getFeatureById,
    filterKecamatan,
    getKpisForRows,
    toggleSort,
    getSortedRows,
    getChartData,
    queryByAttributes,
    queryRadius,
    queryNearest,
    queryPoint,
    queryPriority,
    buildCsvContent
  };
})();
