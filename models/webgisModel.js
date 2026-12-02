/**
 * Model: mengelola fitur kecamatan dari API, filter, agregasi KPI, tabel, dan ekspor CSV.
 */
window.WebgisModel = (function () {
  let layers = {};
  let kecamatanFeatures = [];
  let filteredRows = [];
  let sortKey = 'sawit_rakyat_ha';
  let sortAsc = false;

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

  function filterKecamatan({ kecamatan, aksesibilitas, prioritas }) {
    const features = kecamatanFeatures.filter(feature => {
      const properties = feature.properties;
      if (kecamatan !== 'ALL' && properties.NAME_3 !== kecamatan) return false;
      if (aksesibilitas !== 'ALL' && properties.aksesibilitas !== aksesibilitas) return false;
      if (prioritas !== 'ALL' && properties.prioritas !== prioritas) return false;
      return true;
    });

    filteredRows = features.map(feature => {
      const properties = feature.properties;
      return {
        id: properties._id,
        kecamatan: properties.NAME_3,
        sawit_rakyat_ha: Number(properties.sawit_rakyat_ha) || 0,
        jarak_pks_km: Number(properties.jarak_pks_km) || 0,
        waktu_menit: Number(properties.waktu_menit) || 0,
        pks_terdekat: properties.pks_terdekat || '',
        jml_pks_50km: Number(properties.jml_pks_50km) || 0,
        aksesibilitas: properties.aksesibilitas || 'Rendah',
        prioritas: properties.prioritas || 'Non-Sentra'
      };
    });

    const totalArea = filteredRows.reduce((sum, row) => sum + row.sawit_rakyat_ha, 0);
    const productionCenters = filteredRows.filter(row => row.sawit_rakyat_ha > 0);
    const averageDistance = productionCenters.length
      ? productionCenters.reduce((sum, row) => sum + row.jarak_pks_km, 0) / productionCenters.length
      : 0;
    const areaWithin50Km = filteredRows
      .filter(row => row.jarak_pks_km <= 50)
      .reduce((sum, row) => sum + row.sawit_rakyat_ha, 0);

    return {
      features,
      kpis: {
        totLuas: totalArea,
        jumlahPksDalam: layers.stats.jumlah_pks_dalam,
        avgJarak: averageDistance,
        pct50: totalArea > 0 ? (100 * areaWithin50Km) / totalArea : 0
      }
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

  function getChartData() {
    const rows = kecamatanFeatures.map(feature => ({
      kecamatan: feature.properties.NAME_3,
      sawit_rakyat_ha: Number(feature.properties.sawit_rakyat_ha) || 0,
      jarak_pks_km: Number(feature.properties.jarak_pks_km) || 0,
      aksesibilitas: feature.properties.aksesibilitas
    }));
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
    getKecamatanOptions,
    getLayersData,
    getFeatureById,
    filterKecamatan,
    toggleSort,
    getSortedRows,
    getChartData,
    buildCsvContent
  };
})();
