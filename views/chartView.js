window.ChartView = (function () {
  let chart = null;

  function renderRanking(elementId, rows, valueKey, color, unit) {
    const list = document.getElementById(elementId);
    const maximum = Math.max(0, ...rows.map(row => Number(row[valueKey]) || 0));
    const items = rows.map((row, index) => {
      const value = Number(row[valueKey]) || 0;
      const item = document.createElement('li');
      const number = document.createElement('span');
      number.className = 'no';
      number.textContent = String(index + 1).padStart(2, '0');

      const name = document.createElement('span');
      name.className = 'nm';
      name.textContent = row.kecamatan;

      const track = document.createElement('span');
      track.className = 'track';
      const fill = document.createElement('span');
      fill.className = 'fill';
      fill.style.width = `${maximum ? value / maximum * 100 : 0}%`;
      fill.style.backgroundColor = color;
      track.appendChild(fill);

      const formattedValue = document.createElement('span');
      formattedValue.className = 'v';
      formattedValue.textContent = `${value.toLocaleString('id-ID', { maximumFractionDigits: 1 })} ${unit}`;

      item.append(number, name, track, formattedValue);
      return item;
    });
    list.replaceChildren(...items);
  }

  function renderAll({ topLuas, topJarak, proporsi }) {
    renderRanking('chart-luas', topLuas, 'sawit_rakyat_ha', '#2f7d4b', 'ha');
    renderRanking('chart-jarak', topJarak, 'jarak_pks_km', '#95d6f7', 'km');
    if (chart) chart.destroy();
    chart = new Chart(document.getElementById('chart-prop'), {
      type: 'doughnut',
      data: {
        labels: ['Tinggi (<=25 km)', 'Sedang (25-50 km)', 'Rendah (>50 km)'],
        datasets: [{
          data: proporsi,
          backgroundColor: ['#2f7d4b', '#f2bb2a', '#e4473a'],
          borderColor: '#13201a',
          borderWidth: 2
        }]
      },
      options: {
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: 'bottom',
            labels: { color: '#13201a', font: { family: 'DM Sans' } }
          }
        }
      }
    });
  }

  return { renderAll };
})();
