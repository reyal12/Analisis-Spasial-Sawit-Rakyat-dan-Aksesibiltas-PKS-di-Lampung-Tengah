/**
 * View (Tabel & KPI): mengelola filter, ringkasan, tabel, unduhan CSV, dan form data.
 */
window.TableView = (function () {
  let editingId = null;
  let editingProperties = {};
  let queryRows = [];
  let querySortKey = 'sawit_rakyat_ha';
  let querySortAsc = false;

  function populateKecamatanFilter(kecamatanList) {
    const select = document.getElementById('filter-kec');
    const selectedValue = select.value || 'ALL';
    select.replaceChildren(new Option(`Semua Kecamatan (${kecamatanList.length})`, 'ALL'));
    kecamatanList.forEach(kecamatan => {
      select.add(new Option(
        `${kecamatan.kecamatan} (${kecamatan.sawit_rakyat_ha.toLocaleString('id-ID')} ha)`,
        kecamatan.kecamatan
      ));
    });
    select.value = kecamatanList.some(item => item.kecamatan === selectedValue) ? selectedValue : 'ALL';
  }

  function getFilterValues() {
    return {
      kecamatan: document.getElementById('filter-kec').value,
      aksesibilitas: document.getElementById('filter-aks').value,
      prioritas: document.getElementById('filter-prio').value
    };
  }

  function resetFilterInputs() {
    document.getElementById('filter-kec').value = 'ALL';
    document.getElementById('filter-aks').value = 'ALL';
    document.getElementById('filter-prio').value = 'ALL';
  }

  function renderKpis({ totLuas, jumlahPksDalam, avgJarak, pct50 }) {
    document.getElementById('kpi-luas').textContent = `${Math.round(totLuas).toLocaleString('id-ID')} ha`;
    document.getElementById('kpi-pks').textContent = `${jumlahPksDalam} PKS`;
    document.getElementById('kpi-jarak').textContent = `${avgJarak.toFixed(1)} km`;
    document.getElementById('kpi-terjangkau').textContent = `${pct50.toFixed(1)}%`;
  }

  function renderTable(rows) {
    const tbody = document.querySelector('#data-table tbody');
    const fragment = document.createDocumentFragment();
    rows.forEach(row => {
      const tr = document.createElement('tr');
      const values = [
        row.kecamatan,
        row.sawit_rakyat_ha.toLocaleString('id-ID'),
        row.jarak_pks_km,
        row.waktu_menit,
        row.pks_terdekat,
        row.jml_pks_50km
      ];
      values.forEach(value => {
        const td = document.createElement('td');
        td.textContent = value;
        tr.appendChild(td);
      });

      const accessCell = document.createElement('td');
      const accessPill = document.createElement('span');
      accessPill.className = `pill pill-${row.aksesibilitas.toLowerCase()}`;
      accessPill.textContent = row.aksesibilitas;
      accessCell.appendChild(accessPill);
      tr.appendChild(accessCell);

      const priorityCell = document.createElement('td');
      priorityCell.textContent = row.prioritas;
      tr.appendChild(priorityCell);

      const actionsCell = document.createElement('td');
      const editButton = document.createElement('button');
      editButton.type = 'button';
      editButton.className = 'btn-row-action';
      editButton.dataset.editId = row.id;
      editButton.textContent = 'Ubah';
      const deleteButton = document.createElement('button');
      deleteButton.type = 'button';
      deleteButton.className = 'btn-row-action btn-delete';
      deleteButton.dataset.deleteId = row.id;
      deleteButton.textContent = 'Hapus';
      actionsCell.append(editButton, deleteButton);
      tr.appendChild(actionsCell);
      fragment.appendChild(tr);
    });
    tbody.replaceChildren(fragment);
  }

  function openCreateDialog() {
    editingId = null;
    editingProperties = { kabupaten: 'Lampung Tengah' };
    document.getElementById('feature-form').reset();
    document.getElementById('feature-dialog-title').textContent = 'Tambah data kecamatan';
    document.getElementById('feature-geometry').value = '';
    document.getElementById('feature-dialog').showModal();
  }

  function openEditDialog(feature) {
    editingId = feature.properties._id;
    editingProperties = { ...feature.properties };
    const form = document.getElementById('feature-form');
    Object.entries({
      NAME_3: 'NAME_3',
      sawit_rakyat_ha: 'sawit_rakyat_ha',
      sawit_industri_ha: 'sawit_industri_ha',
      jarak_pks_km: 'jarak_pks_km',
      waktu_menit: 'waktu_menit',
      jml_pks_50km: 'jml_pks_50km',
      pks_terdekat: 'pks_terdekat',
      aksesibilitas: 'aksesibilitas',
      prioritas: 'prioritas'
    }).forEach(([fieldName, propertyName]) => {
      form.elements[fieldName].value = feature.properties[propertyName] ?? '';
    });
    document.getElementById('feature-geometry').value = JSON.stringify(feature.geometry, null, 2);
    document.getElementById('feature-dialog-title').textContent = `Ubah data: ${feature.properties.NAME_3}`;
    document.getElementById('feature-dialog').showModal();
  }

  function getFeatureFormData() {
    const form = document.getElementById('feature-form');
    const properties = { ...editingProperties };
    ['sawit_rakyat_ha', 'sawit_industri_ha', 'jarak_pks_km', 'waktu_menit', 'jml_pks_50km'].forEach(key => {
      properties[key] = Number(form.elements[key].value);
    });
    ['NAME_3', 'pks_terdekat', 'aksesibilitas', 'prioritas'].forEach(key => {
      properties[key] = form.elements[key].value.trim();
    });

    return {
      id: editingId,
      feature: {
        type: 'Feature',
        properties,
        geometry: JSON.parse(document.getElementById('feature-geometry').value)
      }
    };
  }

  function closeFeatureDialog() {
    document.getElementById('feature-dialog').close();
  }

  function showStatus(message, isError = false) {
    const status = document.getElementById('crud-status');
    status.textContent = message;
    status.classList.toggle('status-error', isError);
  }

  function getQueryInputValues() {
    return {
      type: document.getElementById('query-type').value,
      accessibility: document.getElementById('query-accessibility').value,
      minimumArea: document.getElementById('query-min-area').value,
      millName: document.getElementById('query-pks').value,
      radiusKm: document.getElementById('query-radius').value,
      kecamatan: document.getElementById('query-kecamatan').value,
      priorityArea: document.getElementById('query-priority-area').value
    };
  }

  function populateQueryOptions({ kecamatan, pks }) {
    const kecamatanSelect = document.getElementById('query-kecamatan');
    const selectedKecamatan = kecamatanSelect.value;
    kecamatanSelect.replaceChildren(...kecamatan.map(item =>
      new Option(item.kecamatan, item.kecamatan)
    ));
    if (kecamatan.some(item => item.kecamatan === selectedKecamatan)) {
      kecamatanSelect.value = selectedKecamatan;
    }

    const pksSelect = document.getElementById('query-pks');
    const selectedPks = pksSelect.value;
    pksSelect.replaceChildren(...pks.map(name => new Option(name, name)));
    if (pks.includes(selectedPks)) pksSelect.value = selectedPks;
  }

  function setQueryType(type, clickArmed = false) {
    document.querySelectorAll('[data-query-fields]').forEach(fields => {
      fields.hidden = fields.dataset.queryFields !== type;
    });
    document.getElementById('btn-run-query').textContent =
      type === 'point' ? (clickArmed ? 'Batalkan Klik Peta' : 'Pilih Titik di Peta') : 'Jalankan Query';
  }

  function showQueryControlStatus(message, isError = false) {
    const status = document.getElementById('query-control-status');
    status.textContent = message;
    status.classList.toggle('status-error', isError);
  }

  function renderQueryResults(result) {
    queryRows = result.rows;
    const section = document.getElementById('query-results-section');
    section.hidden = false;
    document.getElementById('query-results-title').textContent = result.title;
    document.getElementById('query-results-message').textContent = result.message ||
      `${result.summary.jumlahKecamatan} kecamatan ditemukan.`;
    document.getElementById('query-results-summary').textContent = [
      `Jumlah kecamatan: ${result.summary.jumlahKecamatan}`,
      `Total luas: ${result.summary.totalLuas.toLocaleString('id-ID', { maximumFractionDigits: 2 })} ha`,
      `Rata-rata jarak: ${result.summary.rataJarak.toFixed(2)} km`,
      `Luas dalam jangkauan ≤50 km: ${result.summary.pct50.toFixed(1)}%`
    ].join(' | ');
    renderSortedQueryRows();
  }

  function renderSortedQueryRows() {
    const rows = [...queryRows].sort((a, b) => {
      const first = a[querySortKey];
      const second = b[querySortKey];
      if (typeof first === 'number') return querySortAsc ? first - second : second - first;
      return querySortAsc
        ? String(first).localeCompare(String(second))
        : String(second).localeCompare(String(first));
    });
    const tbody = document.querySelector('#query-results-table tbody');
    const fragment = document.createDocumentFragment();
    rows.forEach(row => {
      const tr = document.createElement('tr');
      [
        row.kecamatan,
        row.sawit_rakyat_ha.toLocaleString('id-ID'),
        `${row.jarak_pks_km.toFixed(2)}`,
        row.pks_terdekat,
        row.jml_pks_50km,
        row.aksesibilitas
      ].forEach(value => {
        const td = document.createElement('td');
        td.textContent = value;
        tr.appendChild(td);
      });
      fragment.appendChild(tr);
    });
    tbody.replaceChildren(fragment);
  }

  function sortQueryResults(key) {
    if (querySortKey === key) querySortAsc = !querySortAsc;
    else {
      querySortKey = key;
      querySortAsc = false;
    }
    renderSortedQueryRows();
  }

  function resetQueryResults() {
    queryRows = [];
    document.getElementById('query-results-section').hidden = true;
    document.getElementById('query-results-message').textContent = '';
    document.getElementById('query-results-summary').textContent = '';
    document.querySelector('#query-results-table tbody').replaceChildren();
  }

  function downloadCsv(csvContent, filename) {
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return {
    populateKecamatanFilter,
    getFilterValues,
    resetFilterInputs,
    renderKpis,
    renderTable,
    getQueryInputValues,
    populateQueryOptions,
    setQueryType,
    showQueryControlStatus,
    renderQueryResults,
    sortQueryResults,
    resetQueryResults,
    openCreateDialog,
    openEditDialog,
    getFeatureFormData,
    closeFeatureDialog,
    showStatus,
    downloadCsv
  };
})();
