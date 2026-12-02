/**
 * View (Tabel & KPI): mengelola dropdown filter, kartu KPI, tabel ringkasan, dan unduhan CSV.
 */
window.TableView = (function () {
  /** Mengisi opsi dropdown kecamatan. */
  function populateKecamatanFilter(kecamatanList) {
    const selKec = document.getElementById('filter-kec');
    selKec.innerHTML = '<option value="ALL">Semua Kecamatan (28)</option>';
    kecamatanList.forEach(k => {
      const opt = document.createElement('option');
      opt.value = k.kecamatan;
      opt.textContent = `${k.kecamatan} (${k.sawit_rakyat_ha.toLocaleString('id-ID')} ha)`;
      selKec.appendChild(opt);
    });
  }

  /** Mengambil nilai filter aktif dari DOM. */
  function getFilterValues() {
    return {
      kecamatan: document.getElementById('filter-kec').value,
      aksesibilitas: document.getElementById('filter-aks').value,
      prioritas: document.getElementById('filter-prio').value
    };
  }

  /** Mengatur ulang seluruh dropdown filter ke nilai awal. */
  function resetFilterInputs() {
    document.getElementById('filter-kec').value = 'ALL';
    document.getElementById('filter-aks').value = 'ALL';
    document.getElementById('filter-prio').value = 'ALL';
  }

  /** Memperbarui nilai kartu KPI. */
  function renderKpis({ totLuas, jumlahPksDalam, avgJarak, pct50 }) {
    document.getElementById('kpi-luas').textContent = Math.round(totLuas).toLocaleString('id-ID') + ' ha';
    document.getElementById('kpi-pks').textContent = jumlahPksDalam + ' PKS';
    document.getElementById('kpi-jarak').textContent = avgJarak.toFixed(1) + ' km';
    document.getElementById('kpi-terjangkau').textContent = pct50.toFixed(1) + '%';
  }

  /** Merender baris tabel ringkasan kecamatan. */
  function renderTable(rows) {
    const tbody = document.querySelector('#data-table tbody');
    tbody.innerHTML = rows.map(r => `
      <tr>
        <td>${r.kecamatan}</td>
        <td>${r.sawit_rakyat_ha.toLocaleString('id-ID')}</td>
        <td>${r.jarak_pks_km}</td>
        <td>${r.waktu_menit}</td>
        <td>${r.pks_terdekat}</td>
        <td>${r.jml_pks_50km}</td>
        <td><span class="pill pill-${r.aksesibilitas.toLowerCase()}">${r.aksesibilitas}</span></td>
        <td>${r.prioritas}</td>
      </tr>
    `).join('');
  }

  /** Memicu unduhan file CSV di browser. */
  function downloadCsv(csvContent, filename) {
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
  }

  return {
    populateKecamatanFilter,
    getFilterValues,
    resetFilterInputs,
    renderKpis,
    renderTable,
    downloadCsv
  };
})();
