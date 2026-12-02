/**
 * View (Grafik): merender grafik batang dan donat menggunakan Chart.js.
 */
window.ChartView = (function () {
  let charts = [];

  function createBarChart(canvasId, labels, label, data, color) {
    return new Chart(document.getElementById(canvasId), {
      type: 'bar',
      data: {
        labels,
        datasets: [{ label, data, backgroundColor: color }]
      },
      options: {
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: '#94a3b8', font: { size: 10 } } },
          y: { ticks: { color: '#94a3b8' } }
        }
      }
    });
  }

  /** Merender seluruh grafik dashboard dari data agregat. */
  function renderAll({ topLuas, topJarak, proporsi }) {
    charts.forEach(chart => chart.destroy());
    charts = [];
    charts.push(createBarChart(
      'chart-luas',
      topLuas.map(k => k.kecamatan),
      'Sawit Rakyat (ha)',
      topLuas.map(k => k.sawit_rakyat_ha),
      '#22c55e'
    ));

    charts.push(createBarChart(
      'chart-jarak',
      topJarak.map(k => k.kecamatan),
      'Jarak ke PKS (km)',
      topJarak.map(k => k.jarak_pks_km),
      '#38bdf8'
    ));

    charts.push(new Chart(document.getElementById('chart-prop'), {
      type: 'doughnut',
      data: {
        labels: ['Tinggi (<=25 km)', 'Sedang (25-50 km)', 'Rendah (>50 km)'],
        datasets: [{ data: proporsi, backgroundColor: ['#22c55e', '#facc15', '#ef4444'] }]
      },
      options: { plugins: { legend: { labels: { color: '#e2e8f0' } } } }
    }));
  }

  return { renderAll };
})();
