window.MapView = (function () {
  let map;
  let kecLayer;
  let kabLayer;
  let digitasiPksLayer;
  let queryLayer;
  let queryClickHandler = null;
  let queryPointCallback = null;
  let digitasiToggleCallback = null;

  function handleQueryClick(event) {
    if (!queryPointCallback) return;
    const callback = queryPointCallback;
    queryPointCallback = null;
    callback(event.latlng);
  }

  function aksColor(aksesibilitas) {
    if (aksesibilitas === 'Tinggi') return '#2f7d4b';
    if (aksesibilitas === 'Sedang') return '#f2bb2a';
    return '#e4473a';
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

  function init(layersData) {
    map = L.map('map');
    queryLayer = L.layerGroup().addTo(map);

    const osm = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map);
    const sat = L.tileLayer('https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}', {
      attribution: 'Google Satellite'
    });

    kecLayer = L.featureGroup().addTo(map);

    kabLayer = L.geoJSON(layersData.kabupaten, {
      style: { fillOpacity: 0, weight: 2.5, color: '#13201a' }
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

    const pksIcon = L.divIcon({
      className: 'pks-marker',
      html: '<span class="pks-icon"><span></span></span>',
      iconSize: [20, 20],
      iconAnchor: [10, 10]
    });
    const pksLayer = L.geoJSON(layersData.pks, {
      pointToLayer: (f, latlng) => L.marker(latlng, {
        icon: pksIcon,
        bubblingMouseEvents: true
      }),
      onEachFeature: (f, layer) => {
        const p = f.properties;
        layer.bindPopup(`
          <b>PKS ${escapeHtml(p.mill_name)}</b> (${p.dalam_lamteng ? 'Dalam Kab.' : 'Perbatasan'})<br>
          Perusahaan: ${escapeHtml(p.company || '-')}<br>
          Grup: ${escapeHtml(p.group_name || '-')}<br>
          Kapasitas: <b>${escapeHtml(p.capacity_tph > 0 ? p.capacity_tph + ' ton TBS/jam' : 'Tidak Diketahui')}</b>
        `);
        layer.on('click', handleQueryClick);
      }
    }).addTo(map);

    const digitasiPksIcon = L.divIcon({
      className: 'digitasi-pks-marker',
      html: '<span class="digitasi-pks-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22"><polygon points="12,2 15.1,8.3 22,9.3 17,14.2 18.2,21 12,17.8 5.8,21 7,14.2 2,9.3 8.9,8.3" fill="#ec4899" stroke="#13201a" stroke-width="2" stroke-linejoin="round"/></svg></span>',
      iconSize: [24, 24],
      iconAnchor: [12, 12]
    });

    digitasiPksLayer = L.geoJSON(null, {
      pointToLayer: (f, latlng) => L.marker(latlng, {
        icon: digitasiPksIcon,
        zIndexOffset: 250,
        bubblingMouseEvents: true
      }),
      onEachFeature: (f, layer) => {
        const p = f.properties || {};
        const kapasitas = Number(p.kapasitas_tph) > 0 ? `${escapeHtml(p.kapasitas_tph)} ton TBS/jam` : 'Tidak Diketahui';
        layer.bindTooltip(
          `<b>[Digitasi] ${escapeHtml(p.nama_pks || 'PKS')}</b><br>${escapeHtml(p.status_wilayah || '-')}`,
          { direction: 'top', offset: [0, -10] }
        );
        layer.bindPopup(`
          <b>[Digitasi Manual] ${escapeHtml(p.nama_pks || '-')}</b><br>
          Wilayah: ${escapeHtml(p.kecamatan_kabupaten || '-')}<br>
          Status Wilayah: <b>${escapeHtml(p.status_wilayah || '-')}</b><br>
          Pengelola: ${escapeHtml(p.jenis_pengelola || '-')}<br>
          Kapasitas Olah: <b>${kapasitas}</b><br>
          Kode Trase: ${escapeHtml(p.trase_code || '-')}<br>
          Sumber Validasi: ${escapeHtml(p.sumber_validasi || '-')}<br>
          Catatan: ${escapeHtml(p.catatan || '-')}
        `);
        layer.on('click', handleQueryClick);
      }
    }).addTo(map);

    map.on('overlayadd', event => {
      if (event.layer === digitasiPksLayer && digitasiToggleCallback) digitasiToggleCallback(true);
    });
    map.on('overlayremove', event => {
      if (event.layer === digitasiPksLayer && digitasiToggleCallback) digitasiToggleCallback(false);
    });

    L.control.layers(
      { OpenStreetMap: osm, 'Google Satellite': sat },
      {
        'Tingkat Aksesibilitas (Kecamatan)': kecLayer,
        'Batas Kab. Lampung Tengah': kabLayer,
        'Lokasi PKS': pksLayer,
        'Digitasi Manual PKS (Titik)': digitasiPksLayer,
        'Rute Kebun ke PKS Terdekat': ruteLayer,
        'Area Layanan PKS (25/50/75 km)': saLayer
      }
    ).addTo(map);
    L.control.scale({ imperial: false }).addTo(map);
    requestAnimationFrame(() => map.invalidateSize());
  }

  function updateKecamatanLayer(features, fitToSelection) {
    kecLayer.clearLayers();
    features.forEach(feature => {
      const properties = feature.properties;
      const area = Math.max(0, Number(properties.sawit_rakyat_ha) || 0);
      const center = L.geoJSON(feature).getBounds().getCenter();
      const marker = L.circleMarker(center, {
        radius: 6 + Math.sqrt(area) / 2.2,
        fillColor: aksColor(properties.aksesibilitas),
        color: '#13201a',
        weight: 1.5,
        fillOpacity: 0.55
      });
      marker.bindPopup(`
        <b>Kec. ${escapeHtml(properties.NAME_3)}</b><br>
        Sawit Rakyat: <b>${Number(properties.sawit_rakyat_ha).toLocaleString('id-ID')} ha</b><br>
        Sawit Industri: ${Number(properties.sawit_industri_ha).toLocaleString('id-ID')} ha<br>
        Jarak PKS Terdekat: <b>${escapeHtml(properties.jarak_pks_km)} km</b> (${escapeHtml(properties.waktu_menit)} menit)<br>
        PKS Terdekat: <b>${escapeHtml(properties.pks_terdekat)}</b><br>
        Jumlah PKS (&le;50 km): <b>${escapeHtml(properties.jml_pks_50km)}</b><br>
        Aksesibilitas: <b>${escapeHtml(properties.aksesibilitas)}</b> | ${escapeHtml(properties.prioritas)}
      `);
      marker.on('click', handleQueryClick);
      kecLayer.addLayer(marker);
    });
    if (fitToSelection && features.length > 0) {
      map.fitBounds(kecLayer.getBounds(), { padding: [25, 25] });
    }
  }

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

  function setDigitasiPksLayer(geojson) {
    if (!digitasiPksLayer) return;
    digitasiPksLayer.clearLayers();
    if (geojson && Array.isArray(geojson.features) && geojson.features.length > 0) {
      digitasiPksLayer.addData(geojson);
    }
  }

  function setDigitasiPksVisibility(visible) {
    if (!map || !digitasiPksLayer) return;
    if (visible && !map.hasLayer(digitasiPksLayer)) {
      map.addLayer(digitasiPksLayer);
    } else if (!visible && map.hasLayer(digitasiPksLayer)) {
      map.removeLayer(digitasiPksLayer);
    }
  }

  function onDigitasiLayerToggle(callback) {
    digitasiToggleCallback = callback;
  }

  function clearQueryLayer() {
    queryLayer.clearLayers();
  }

  return {
    init,
    updateKecamatanLayer,
    setDigitasiPksLayer,
    setDigitasiPksVisibility,
    onDigitasiLayerToggle,
    fitToKabupaten,
    showQueryResult,
    setQueryClickMode,
    clearQueryLayer
  };
})();
