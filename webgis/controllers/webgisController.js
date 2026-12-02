/**
 * Controller: mengatur alur data antara WebgisModel, views, dan API.
 */
window.WebgisController = (function (Model, MapView, ChartView, TableView, Api) {
  function applyFilters() {
    const filters = TableView.getFilterValues();
    const { features, kpis } = Model.filterKecamatan(filters);
    MapView.updateKecamatanLayer(features, filters.kecamatan !== 'ALL');
    TableView.renderKpis(kpis);
    TableView.renderTable(Model.getSortedRows());
  }

  async function refreshData() {
    const featureCollection = await Api.getKecamatan();
    Model.setKecamatanFeatures(featureCollection);
    TableView.populateKecamatanFilter(Model.getKecamatanOptions());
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
  }

  async function init() {
    bindEvents();
    try {
      const [layers, features] = await Promise.all([Api.getLayers(), Api.getKecamatan()]);
      Model.setInitialData(layers, features);
      MapView.init(Model.getLayersData());
      TableView.populateKecamatanFilter(Model.getKecamatanOptions());
      ChartView.renderAll(Model.getChartData());
      applyFilters();
    } catch (error) {
      TableView.showStatus(`WebGIS gagal dimuat: ${error.message}`, true);
    }
  }

  return { init };
})(window.WebgisModel, window.MapView, window.ChartView, window.TableView, window.WebgisApi);

document.addEventListener('DOMContentLoaded', window.WebgisController.init);
