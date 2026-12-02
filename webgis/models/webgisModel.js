/**
 * Model: mengelola data spasial, filter, agregasi KPI, pengurutan tabel, dan ekspor CSV.
 */
window.WebgisModel = (function () {
  const rawData = window.WEBGIS_DATA;
  let filteredRows = [];
  let sortKey = 'sawit_rakyat_ha';
  let sortAsc = false;

  /** Mengembalikan daftar ringkasan kecamatan untuk opsi filter. */
  function getKecamatanOptions() {
    return rawData.stats.kecamatan;
  }

  /** Mengembalikan layer GeoJSON statis untuk peta. */
  function getLayersData() {
    return {
      kabupaten: rawData.kabupaten,
      serviceArea: rawData.service_area,
      rute: rawData.rute,
      pks: rawData.pks
    };
  }

  /** Menyaring feature kecamatan berdasarkan kriteria dan menghitung KPI. */
  function filterKecamatan({ kecamatan, aksesibilitas, prioritas }) {
    const features = rawData.kecamatan.features.filter(f => {
      const p = f.properties;
      if (kecamatan !== 'ALL' && p.NAME_3 !== kecamatan) return false;
      if (aksesibilitas !== 'ALL' && p.aksesibilitas !== aksesibilitas) return false;
      if (prioritas !== 'ALL' && p.prioritas !== prioritas) return false;
      return true;
    });

    filteredRows = features.map(f => ({
      kecamatan: f.properties.NAME_3,
      sawit_rakyat_ha: f.properties.sawit_rakyat_ha,
      jarak_pks_km: f.properties.jarak_pks_km,
      waktu_menit: f.properties.waktu_menit,
      pks_terdekat: f.properties.pks_terdekat,
      jml_pks_50km: f.properties.jml_pks_50km,
      aksesibilitas: f.properties.aksesibilitas,
      prioritas: f.properties.prioritas
    }));

    const totLuas = filteredRows.reduce((s, r) => s + r.sawit_rakyat_ha, 0);
    const sentra = filteredRows.filter(r => r.sawit_rakyat_ha > 0);
    const avgJarak = sentra.length
      ? sentra.reduce((s, r) => s + r.jarak_pks_km, 0) / sentra.length
      : 0;
    const luas50 = filteredRows
      .filter(r => r.jarak_pks_km <= 50)
      .reduce((s, r) => s + r.sawit_rakyat_ha, 0);
    const pct50 = totLuas > 0 ? (100 * luas50) / totLuas : 0;

    return {
      features,
      kpis: {
        totLuas,
        jumlahPksDalam: rawData.stats.jumlah_pks_dalam,
        avgJarak,
        pct50
      }
    };
  }

  /** Mengubah kunci/arah pengurutan tabel. */
  function toggleSort(key) {
    if (sortKey === key) sortAsc = !sortAsc;
    else {
      sortKey = key;
      sortAsc = false;
    }
  }

  /** Mengembalikan salinan baris yang sudah diurutkan. */
  function getSortedRows() {
    return [...filteredRows].sort((a, b) => {
      const va = a[sortKey];
      const vb = b[sortKey];
      if (typeof va === 'number') return sortAsc ? va - vb : vb - va;
      return sortAsc
        ? String(va).localeCompare(String(vb))
        : String(vb).localeCompare(String(va));
    });
  }

  /** Menghitung dataset agregat untuk seluruh grafik Chart.js. */
  function getChartData() {
    const allKec = rawData.stats.kecamatan;
    const topLuas = [...allKec].sort((a, b) => b.sawit_rakyat_ha - a.sawit_rakyat_ha).slice(0, 10);
    const topJarak = [...allKec].sort((a, b) => b.jarak_pks_km - a.jarak_pks_km).slice(0, 10);
    const sumByAks = kelas =>
      allKec.filter(k => k.aksesibilitas === kelas).reduce((s, k) => s + k.sawit_rakyat_ha, 0);

    return {
      topLuas,
      topJarak,
      proporsi: [sumByAks('Tinggi'), sumByAks('Sedang'), sumByAks('Rendah')]
    };
  }

  /** Membentuk string CSV dari baris yang sedang terfilter. */
  function buildCsvContent() {
    const headers = [
      'Kecamatan', 'Sawit_Rakyat_ha', 'Jarak_PKS_km', 'Waktu_menit',
      'PKS_Terdekat', 'Jml_PKS_50km', 'Aksesibilitas', 'Prioritas'
    ];
    const lines = [headers.join(',')];
    filteredRows.forEach(r => {
      lines.push([
        r.kecamatan,
        r.sawit_rakyat_ha,
        r.jarak_pks_km,
        r.waktu_menit,
        `"${r.pks_terdekat}"`,
        r.jml_pks_50km,
        r.aksesibilitas,
        `"${r.prioritas}"`
      ].join(','));
    });
    return lines.join('\n');
  }

  return {
    getKecamatanOptions,
    getLayersData,
    filterKecamatan,
    toggleSort,
    getSortedRows,
    getChartData,
    buildCsvContent
  };
})();
