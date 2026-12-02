/**
 * Controller: menghubungkan WebgisModel dengan MapView, ChartView, dan TableView serta menangani event UI.
 */
window.WebgisController = (function (Model, MapView, ChartView, TableView) {
  function applyFilters() {
    const filters = TableView.getFilterValues();
    const { features, kpis } = Model.filterKecamatan(filters);

    MapView.updateKecamatanLayer(features, filters.kecamatan !== 'ALL');
    TableView.renderKpis(kpis);
    TableView.renderTable(Model.getSortedRows());
  }

  function resetFilters() {
    TableView.resetFilterInputs();
    applyFilters();
    MapView.fitToKabupaten();
  }

  function handleSort(key) {
    Model.toggleSort(key);
    TableView.renderTable(Model.getSortedRows());
  }

  function handleExportCsv() {
    const csvContent = Model.buildCsvContent();
    TableView.downloadCsv(csvContent, 'ringkasan_sawit_lampung_tengah.csv');
  }

  function bindEvents() {
    ['filter-kec', 'filter-aks', 'filter-prio'].forEach(id => {
      document.getElementById(id).addEventListener('change', applyFilters);
    });

    document.getElementById('btn-reset').addEventListener('click', resetFilters);
    document.getElementById('btn-export').addEventListener('click', handleExportCsv);

    document.querySelectorAll('#data-table th[data-sort]').forEach(th => {
      th.addEventListener('click', () => handleSort(th.getAttribute('data-sort')));
    });
  }

  /** Titik masuk inisialisasi aplikasi WebGIS. */
  function init() {
    MapView.init(Model.getLayersData());
    TableView.populateKecamatanFilter(Model.getKecamatanOptions());
    ChartView.renderAll(Model.getChartData());
    bindEvents();
    applyFilters();
  }

  return { init };
})(window.WebgisModel, window.MapView, window.ChartView, window.TableView);

document.addEventListener('DOMContentLoaded', window.WebgisController.init);
