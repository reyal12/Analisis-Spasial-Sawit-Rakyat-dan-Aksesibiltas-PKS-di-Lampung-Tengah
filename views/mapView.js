/**
 * View (Peta): mengelola inisialisasi Leaflet, layer spasial, popup, dan kontrol layer.
 */
window.MapView = (function () {
  let map;
  let kecLayer;
  let kabLayer;
  let queryLayer;
  let queryClickHandler = null;
  let queryPointCallback = null;

  function handleQueryClick(event) {
    if (!queryPointCallback) return;
    const callback = queryPointCallback;
    queryPointCallback = null;
    callback(event.latlng);
  }

  function aksColor(aksesibilitas) {
    if (aksesibilitas === 'Tinggi') return '#22c55e';
    if (aksesibilitas === 'Sedang') return '#facc15';
    return '#ef4444';
  }

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, character => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;'
    })[character]);
  }

  /** Menginisialisasi peta Leaflet beserta seluruh layer dasar dan tematik. */
  function init(layersData) {
    map = L.map('map');
    queryLayer = L.layerGroup().addTo(map);

    const osm = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map);
    const sat = L.tileLayer('https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}', {
      attribution: 'Google Satellite'
    });

    kecLayer = L.geoJSON(null, {
      style: f => ({
        fillColor: aksColor(f.properties.aksesibilitas),
        weight: 1.1,
        color: '#334155',
        fillOpacity: 0.62
      }),
      onEachFeature: (f, layer) => {
        const p = f.properties;
        layer.bindPopup(`
          <b>Kec. ${escapeHtml(p.NAME_3)}</b><br>
          Sawit Rakyat: <b>${Number(p.sawit_rakyat_ha).toLocaleString('id-ID')} ha</b><br>
          Sawit Industri: ${Number(p.sawit_industri_ha).toLocaleString('id-ID')} ha<br>
          Jarak PKS Terdekat: <b>${escapeHtml(p.jarak_pks_km)} km</b> (${escapeHtml(p.waktu_menit)} menit)<br>
          PKS Terdekat: <b>${escapeHtml(p.pks_terdekat)}</b><br>
          Jumlah PKS (&le;50 km): <b>${escapeHtml(p.jml_pks_50km)}</b><br>
          Aksesibilitas: <b>${escapeHtml(p.aksesibilitas)}</b> | ${escapeHtml(p.prioritas)}
        `);
        layer.on('click', handleQueryClick);
      }
    }).addTo(map);

    kabLayer = L.geoJSON(layersData.kabupaten, {
      style: { fillOpacity: 0, weight: 2.5, color: '#0f172a' }
    }).addTo(map);
    map.fitBounds(kabLayer.getBounds(), { padding: [15, 15] });

    const saLayer = L.geoJSON(layersData.serviceArea, {
      style: f => ({
        fillColor: f.properties.radius_km === 25 ? '#22c55e' : (f.properties.radius_km === 50 ? '#facc15' : '#fb923c'),
        color: '#475569',
        weight: 1,
        fillOpacity: 0.25
      })
    });

    const ruteLayer = L.geoJSON(layersData.rute, {
      style: { color: '#0284c7', weight: 2.0, dashArray: '4 4', opacity: 0.9 }
    }).addTo(map);

    const pksLayer = L.geoJSON(layersData.pks, {
      pointToLayer: (f, latlng) => {
        const cap = f.properties.capacity_tph;
        const col = cap > 60 ? '#dc2626' : (cap >= 30 ? '#f97316' : '#eab308');
        return L.circleMarker(latlng, {
          radius: cap > 60 ? 8.5 : (cap >= 30 ? 7 : 5.5),
          fillColor: col,
          color: '#ffffff',
          weight: 1.5,
          fillOpacity: 0.95
        });
      },
      onEachFeature: (f, layer) => {
        const p = f.properties;
        layer.bindPopup(`
          <b>PKS ${escapeHtml(p.mill_name)}</b> (${p.dalam_lamteng ? 'Dalam Kab.' : 'Perbatasan'})<br>
          Perusahaan: ${escapeHtml(p.company || '-')}<br>
          Grup: ${escapeHtml(p.group_name || '-')}<br>
          Kapasitas: <b>${escapeHtml(p.capacity_tph > 0 ? p.capacity_tph + ' ton TBS/jam' : 'Tidak Diketahui')}</b>
        `);
      }
    }).addTo(map);

    L.control.layers(
      { OpenStreetMap: osm, 'Google Satellite': sat },
      {
        'Tingkat Aksesibilitas (Kecamatan)': kecLayer,
        'Batas Kab. Lampung Tengah': kabLayer,
        'Lokasi PKS': pksLayer,
        'Rute Kebun ke PKS Terdekat': ruteLayer,
        'Area Layanan PKS (25/50/75 km)': saLayer
      }
    ).addTo(map);
  }

  /** Memperbarui layer kecamatan terfilter dan melakukan zoom jika memilih satu kecamatan. */
  function updateKecamatanLayer(features, fitToSelection) {
    kecLayer.clearLayers();
    kecLayer.addData({ type: 'FeatureCollection', features });
    if (fitToSelection && features.length > 0) {
      map.fitBounds(kecLayer.getBounds(), { padding: [25, 25] });
    }
  }

  /** Mengembalikan tampilan peta ke batas seluruh Kabupaten Lampung Tengah. */
  function fitToKabupaten() {
    map.fitBounds(kabLayer.getBounds(), { padding: [15, 15] });
  }

  function showQueryResult(features, overlayGeometry, clickedPoint, nearestPks) {
    queryLayer.clearLayers();
    if (overlayGeometry) {
      queryLayer.addLayer(L.geoJSON({
        type: 'Feature',
        properties: {},
        geometry: overlayGeometry
      }, {
        style: { color: '#a855f7', weight: 2, fillColor: '#a855f7', fillOpacity: 0.12 }
      }));
    }
    if (features.length) {
      queryLayer.addLayer(L.geoJSON({
        type: 'FeatureCollection',
        features
      }, {
        style: { color: '#a855f7', weight: 3, fillColor: '#c084fc', fillOpacity: 0.45 }
      }));
    }
    if (clickedPoint) {
      queryLayer.addLayer(L.circleMarker(
        [clickedPoint.coordinates[1], clickedPoint.coordinates[0]],
        { radius: 7, color: '#ffffff', weight: 2, fillColor: '#a855f7', fillOpacity: 1 }
      ));
    }
    if (nearestPks) {
      queryLayer.addLayer(L.circleMarker(
        [nearestPks.geometry.coordinates[1], nearestPks.geometry.coordinates[0]],
        { radius: 10, color: '#ffffff', weight: 2, fillColor: '#0ea5e9', fillOpacity: 1 }
      ));
    }
  }

  function setQueryClickMode(enabled, onPoint) {
    if (queryClickHandler) map.off('click', queryClickHandler);
    queryClickHandler = null;
    queryPointCallback = enabled ? onPoint : null;
    map.getContainer().style.cursor = enabled ? 'crosshair' : '';
    if (enabled) {
      queryClickHandler = handleQueryClick;
      map.on('click', queryClickHandler);
    }
  }

  function clearQueryLayer() {
    queryLayer.clearLayers();
  }

  return {
    init,
    updateKecamatanLayer,
    fitToKabupaten,
    showQueryResult,
    setQueryClickMode,
    clearQueryLayer
  };
})();
