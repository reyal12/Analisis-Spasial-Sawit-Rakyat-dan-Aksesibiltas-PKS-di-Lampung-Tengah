window.WebgisApi = (function () {
  async function request(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: { 'Content-Type': 'application/json', ...options.headers }
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.error || `Permintaan gagal (${response.status}).`);
    }
    return response.status === 204 ? null : response.json();
  }

  return {
    getLayers: () => request('/api/layers'),
    getKecamatan: () => request('/api/kecamatan'),
    createKecamatan: feature => request('/api/kecamatan', {
      method: 'POST',
      body: JSON.stringify(feature)
    }),
    updateKecamatan: (id, feature) => request(`/api/kecamatan/${encodeURIComponent(id)}`, {
      method: 'PUT',
      body: JSON.stringify(feature)
    }),
    deleteKecamatan: id => request(`/api/kecamatan/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    })
  };
})();
