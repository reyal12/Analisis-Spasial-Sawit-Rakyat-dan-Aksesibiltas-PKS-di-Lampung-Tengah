window.WebgisController = (function (Model, MapView, ChartView, TableView, Api) {
  let activeQueryResult = null;
  let queryClickArmed = false;

  function applyFilters() {
    const filters = TableView.getFilterValues();
    const { features, kpis } = Model.filterKecamatan(filters);
    MapView.updateKecamatanLayer(features, filters.kecamatan !== 'ALL');
    const hasActiveFilters = Object.values(filters).some(value => value !== 'ALL');
    let displayedKpis = kpis;
    if (activeQueryResult !== null && hasActiveFilters) {
      const filteredIds = new Set(features.map(feature => String(feature.properties._id)));
      const matchingQueryFeatures = activeQueryResult.features.filter(feature =>
        filteredIds.has(String(feature.properties._id))
      );
      const matchingQueryRows = activeQueryResult.rows.filter(row =>
        filteredIds.has(String(row.id))
      );
      displayedKpis = Model.getKpisForRows(matchingQueryRows);
      ChartView.renderAll(Model.getChartData(matchingQueryFeatures, matchingQueryRows));
    } else if (activeQueryResult !== null) {
      ChartView.renderAll(Model.getChartData());
    }
    TableView.renderKpis(displayedKpis);
    TableView.renderTable(Model.getSortedRows());
  }

  async function refreshData() {
    const featureCollection = await Api.getKecamatan();
    Model.setKecamatanFeatures(featureCollection);
    TableView.populateKecamatanFilter(Model.getKecamatanOptions());
    TableView.populateQueryOptions(Model.getQueryOptions());
    ChartView.renderAll(Model.getChartData());
    applyFilters();
  }

  function stopQueryClickMode() {
    queryClickArmed = false;
    MapView.setQueryClickMode(false);
    TableView.setQueryType(document.getElementById('query-type').value, false);
  }

  function showQueryResult(result) {
    activeQueryResult = result;
    MapView.showQueryResult(
      result.features,
      result.overlayGeometry,
      result.clickedPoint,
      result.nearestPks
    );
    TableView.renderQueryResults(result);
    TableView.showQueryControlStatus(`${result.summary.jumlahKecamatan} kecamatan ditemukan.`);
    applyFilters();
  }

  function handleMapPoint(latlng) {
    try {
      const result = Model.queryPoint(latlng.lat, latlng.lng);
      stopQueryClickMode();
      showQueryResult(result);
    } catch (error) {
      stopQueryClickMode();
      TableView.showQueryControlStatus(error.message, true);
    }
  }

  function handleRunQuery() {
    const values = TableView.getQueryInputValues();
    if (values.type === 'point') {
      if (queryClickArmed) {
        stopQueryClickMode();
        TableView.showQueryControlStatus('Mode klik titik dibatalkan.');
      } else {
        queryClickArmed = true;
        TableView.setQueryType('point', true);
        TableView.showQueryControlStatus('Klik lokasi pada peta untuk menjalankan query titik.');
        MapView.setQueryClickMode(true, handleMapPoint);
      }
      return;
    }

    try {
      let result;
      if (values.type === 'attribute') {
        const minimumArea = values.minimumArea.trim() === '' ? null : Number(values.minimumArea);
        if (values.accessibility !== 'ALL' && !['Tinggi', 'Sedang', 'Rendah'].includes(values.accessibility)) {
          throw new Error('Pilih kelas aksesibilitas yang valid.');
        }
        result = Model.queryByAttributes(values.accessibility, minimumArea);
      } else if (values.type === 'buffer') {
        result = Model.queryRadius(values.millName, Number(values.radiusKm));
      } else if (values.type === 'nearest') {
        result = Model.queryNearest(values.kecamatan);
      } else if (values.type === 'priority') {
        result = Model.queryPriority(Number(values.priorityArea));
      } else {
        throw new Error('Jenis query tidak dikenal.');
      }
      showQueryResult(result);
    } catch (error) {
      TableView.showQueryControlStatus(error.message, true);
    }
  }

  function resetQuery() {
    stopQueryClickMode();
    activeQueryResult = null;
    MapView.clearQueryLayer();
    TableView.resetQueryResults();
    TableView.showQueryControlStatus('');
    ChartView.renderAll(Model.getChartData());
    applyFilters();
  }

  async function handleSubmit(event) {
    event.preventDefault();
    try {
      const { id, feature } = TableView.getFeatureFormData();
      if (id === null) await Api.createKecamatan(feature);
      else await Api.updateKecamatan(id, feature);
      TableView.closeFeatureDialog();
      TableView.showStatus(`Data Kecamatan ${feature.properties.NAME_3} berhasil disimpan ke MySQL.`);
      resetQuery();
      await refreshData();
    } catch (error) {
      TableView.showStatus(error.message, true);
    }
  }

  async function handleTableAction(event) {
    const editButton = event.target.closest('[data-edit-id]');
    if (editButton) {
      const feature = Model.getFeatureById(editButton.dataset.editId);
      if (feature) TableView.openEditDialog(feature);
      return;
    }

    const deleteButton = event.target.closest('[data-delete-id]');
    if (!deleteButton) return;
    const feature = Model.getFeatureById(deleteButton.dataset.deleteId);
    if (!feature || !window.confirm(`Hapus data Kecamatan ${feature.properties.NAME_3}?`)) return;

    try {
      await Api.deleteKecamatan(deleteButton.dataset.deleteId);
      TableView.showStatus(`Data Kecamatan ${feature.properties.NAME_3} berhasil dihapus.`);
      resetQuery();
      await refreshData();
    } catch (error) {
      TableView.showStatus(error.message, true);
    }
  }

  function handleSort(key) {
    Model.toggleSort(key);
    TableView.renderTable(Model.getSortedRows());
  }

  function handleExportCsv() {
    TableView.downloadCsv(Model.buildCsvContent(), 'ringkasan_sawit_lampung_tengah.csv');
  }

  function bindEvents() {
    ['filter-kec', 'filter-aks', 'filter-prio'].forEach(id => {
      document.getElementById(id).addEventListener('change', applyFilters);
    });
    document.getElementById('btn-reset').addEventListener('click', () => {
      TableView.resetFilterInputs();
      applyFilters();
      MapView.fitToKabupaten();
    });
    document.getElementById('btn-export').addEventListener('click', handleExportCsv);
    document.getElementById('btn-add-feature').addEventListener('click', TableView.openCreateDialog);
    document.getElementById('btn-close-dialog').addEventListener('click', TableView.closeFeatureDialog);
    document.getElementById('btn-cancel-dialog').addEventListener('click', TableView.closeFeatureDialog);
    document.getElementById('feature-form').addEventListener('submit', handleSubmit);
    document.querySelector('#data-table tbody').addEventListener('click', handleTableAction);
    document.querySelectorAll('#data-table th[data-sort]').forEach(th => {
      th.addEventListener('click', () => handleSort(th.getAttribute('data-sort')));
    });
    document.getElementById('query-type').addEventListener('change', event => {
      if (queryClickArmed) stopQueryClickMode();
      TableView.setQueryType(event.target.value);
    });
    document.getElementById('btn-run-query').addEventListener('click', handleRunQuery);
    document.getElementById('btn-reset-query').addEventListener('click', resetQuery);
    document.querySelectorAll('#query-results-table th[data-query-sort]').forEach(th => {
      th.addEventListener('click', () => TableView.sortQueryResults(th.dataset.querySort));
    });
    const digitasiToggle = document.getElementById('toggle-digitasi-pks');
    if (digitasiToggle) {
      digitasiToggle.addEventListener('change', event => {
        MapView.setDigitasiPksVisibility(event.target.checked);
      });
      MapView.onDigitasiLayerToggle(visible => {
        digitasiToggle.checked = visible;
      });
    }
  }

  async function init() {
    bindEvents();
    try {
      const [layers, features, digitasiPks] = await Promise.all([
        Api.getLayers(),
        Api.getKecamatan(),
        Model.loadDigitasiPksLayer()
      ]);
      Model.setInitialData(layers, features);
      MapView.init(Model.getLayersData());
      MapView.setDigitasiPksLayer(digitasiPks);
      const digitasiToggle = document.getElementById('toggle-digitasi-pks');
      if (digitasiToggle) MapView.setDigitasiPksVisibility(digitasiToggle.checked);
      TableView.populateKecamatanFilter(Model.getKecamatanOptions());
      TableView.populateQueryOptions(Model.getQueryOptions());
      TableView.setQueryType(document.getElementById('query-type').value);
      ChartView.renderAll(Model.getChartData());
      applyFilters();
    } catch (error) {
      TableView.showStatus(`WebGIS gagal dimuat: ${error.message}`, true);
    }
  }

  return { init };
})(window.WebgisModel, window.MapView, window.ChartView, window.TableView, window.WebgisApi);

document.addEventListener('DOMContentLoaded', window.WebgisController.init);
