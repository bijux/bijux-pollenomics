/* Site metadata and model grids retain independent identities and denominators. */
(() => {
  'use strict';
  const data = window.SWEDISH_ATLAS;
  const byId = id => document.getElementById(id);
  const grids = data.grids.features;
  const sites = data.sites.features;
  const period = byId('window');
  const metric = byId('metric');
  const quality = byId('quality');
  const grid = byId('grid');
  const site = byId('site');
  const selected = byId('selection');
  let active = null;
  const option = (parent, value, label) => {
    const element = document.createElement('option');
    element.value = value;
    element.textContent = label;
    parent.append(element);
  };
  data.windows.forEach(row => option(period, String(row.younger_bp), `${row.younger_bp}–${row.older_bp} BP`));
  grids.forEach(row => option(grid, row.id, `Grid ${row.id}`));
  sites.forEach(row => option(site, row.id, `${row.properties.name} (${row.id})`));
  function value(row, key) {
    if (!row || row.status !== 'eligible') return 'Unavailable';
    const result = row[key];
    return result === null || result === undefined ? 'Unavailable' : `${result}%`;
  }
  function windowPair(feature) {
    const index = feature.properties.windows.findIndex(row => String(row.younger_bp) === period.value);
    return [feature.properties.windows[index], feature.properties.windows[index + 1]];
  }
  function visibleGrids() {
    return grids.filter(feature => {
      const [row, older] = windowPair(feature);
      if (!row) return false;
      if (quality.value !== 'high') return true;
      return row.quality === 'high' && (metric.value !== 'change' || (older && older.quality === 'high'));
    });
  }
  function supported(feature) {
    const [row, older] = windowPair(feature);
    if (!row || row.status !== 'eligible') return false;
    if (metric.value === 'change') return !!older && older.status === 'eligible' && row.open_land !== null && older.open_land !== null;
    if (metric.value === 'coverage') return true;
    return row[metric.value] !== null && row[metric.value] !== undefined;
  }
  function refreshSupport() {
    const current = visibleGrids();
    const usable = current.filter(supported);
    const review = data.review_cohorts[quality.value === 'high' ? 'both_high' : 'fixed_recent'];
    const reviewCount = review.bands.reduce((sum, band) => sum + band.grid_count, 0);
    byId('review-caption').textContent = `Landscape review: ${review.cohort}; ${reviewCount} cells across five bands. The historical holdout above is a separate fixed source.`;
    byId('review-figure').src = quality.value === 'high' ? 'review-figures-high-quality.svg' : 'review-figures.svg';
    byId('comparison').textContent = `KK10 comparison unavailable for ${period.options[period.selectedIndex].text}: source identity, coastal denominator and matched time support have not been qualified.`;
    byId('support').textContent = `${usable.length} eligible modeled cells of ${current.length} represented after the quality filter; source frame ${grids.length} cells. Site metadata: ${sites.length} records; no site is implied to have a local estimate.`;
  }
  function showGrid() {
    active = 'grid';
    const feature = grids.find(row => row.id === grid.value);
    if (!byId('show-grids').checked || !feature) { selected.textContent = 'Grid layer unavailable or hidden.'; return; }
    const index = feature.properties.windows.findIndex(row => String(row.younger_bp) === period.value);
    const row = feature.properties.windows[index];
    if (!row || !visibleGrids().includes(feature)) { selected.textContent = 'Grid is outside the selected quality support; change requires both endpoint windows to meet the filter.'; return; }
    let detail = value(row, metric.value);
    if (metric.value === 'coverage') detail = row.status;
    if (metric.value === 'change') {
      const older = feature.properties.windows[index + 1];
      detail = row.status === 'eligible' && older && older.status === 'eligible' && row.open_land !== null && older.open_land !== null ? `${(row.open_land - older.open_land).toFixed(4)} percentage points` : 'Unavailable: either adjacent source window lacks support.';
    }
    const ring = feature.geometry.coordinates[0];
    selected.textContent = `Grid ${feature.id}; ${row.younger_bp}–${row.older_bp} BP; ${metric.options[metric.selectedIndex].text}: ${detail}. Status ${row.status}; quality ${row.quality}. Source footprint CRS84 longitude ${ring[0][0]}–${ring[2][0]}°E, latitude ${ring[0][1]}–${ring[2][1]}°N. Whole-degree modeled cell; not a local lake estimate.`;
    const history = document.createElement('a');
    history.href = `../cell-histories/cells/${encodeURIComponent(feature.id)}/history.csv`;
    history.textContent = ' Open this cell’s full source-window history.';
    selected.append(history);
  }
  function showSite() {
    active = 'site';
    const feature = sites.find(row => row.id === site.value);
    if (!byId('show-sites').checked || !feature) { selected.textContent = 'Site metadata layer unavailable or hidden.'; return; }
    const p = feature.properties;
    const [longitude, latitude] = feature.geometry.coordinates;
    selected.textContent = `${p.name}: source location ${longitude}°E, ${latitude}°N (CRS84). Source site metadata, ${p.source_sample_count} source samples and ${p.source_window_count === null ? "an unreported number of" : p.source_window_count} source windows in the metadata. Selected display period ${period.options[period.selectedIndex].text}; metadata counts are not period-specific. Local fit and site dossier unavailable.`;
    const key = period.value === '0' ? 'younger' : period.value === '100' ? 'older' : null;
    if (feature.id === 'neotoma:28872:39241:54001' && key) {
      const pollen = data.pollen[key];
      selected.textContent += ` Native rye pollen: ${pollen.positive} positive, ${pollen.unreported} unreported samples in this half-open point-age screen. Missing age bounds and cross-provider identity remain unresolved; point ages do not establish grid-window correspondence.`;
      const record = document.createElement('a');
      record.href = '../../pollen-reconstruction/native-cereal-window-witness/README.md';
      record.textContent = ' Read the point-age source account.';
      selected.append(record);
    }
  }
  function drawMap() {
    const ns = 'http://www.w3.org/2000/svg';
    const gridLayer = byId('grid-layer');
    const siteLayer = byId('site-layer');
    gridLayer.replaceChildren(); siteLayer.replaceChildren();
    const x = longitude => (longitude - 10) * 40;
    const y = latitude => (71 - latitude) * 40;
    const activate = (element, action) => {
      element.setAttribute('tabindex', '0');
      element.setAttribute('role', 'button');
      element.addEventListener('click', action);
      element.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); action(); }
      });
    };
    if (byId('show-grids').checked) visibleGrids().forEach(feature => {
      const row = feature.properties.windows.find(w => String(w.younger_bp) === period.value);
      const ring = feature.geometry.coordinates[0];
      const rect = document.createElementNS(ns, 'rect');
      rect.setAttribute('x', x(ring[0][0])); rect.setAttribute('y', y(ring[2][1]));
      rect.setAttribute('width', '40'); rect.setAttribute('height', '40');
      const index = feature.properties.windows.indexOf(row);
      const older = feature.properties.windows[index + 1];
      let number = metric.value === 'coverage' ? (row.status === 'eligible' ? 1 : null) : row[metric.value];
      if (metric.value === 'change') number = row.status === 'eligible' && older && older.status === 'eligible' && row.open_land !== null && older.open_land !== null ? row.open_land - older.open_land : null;
      rect.setAttribute('fill', row.status !== 'eligible' || number === null || number === undefined ? 'url(#missing)' : number === 0 ? '#ffe5a1' : number < 0 ? '#7852a8' : '#5cb6a4');
      rect.setAttribute('aria-label', `Grid ${feature.id}, ${row.status}`);
      activate(rect, () => { grid.value = feature.id; showGrid(); });
      gridLayer.append(rect);
    });
    if (byId('show-sites').checked) sites.forEach(feature => {
      const dot = document.createElementNS(ns, 'circle');
      dot.setAttribute('cx', x(feature.geometry.coordinates[0]));
      dot.setAttribute('cy', y(feature.geometry.coordinates[1]));
      dot.setAttribute('r', '5'); dot.setAttribute('fill', '#b3410c');
      dot.setAttribute('aria-label', `Source site ${feature.properties.name}`);
      activate(dot, () => { site.value = feature.id; showSite(); });
      siteLayer.append(dot);
    });
  }
  [period, quality, metric, byId('show-grids'), byId('show-sites')].forEach(control => control.addEventListener('change', () => { refreshSupport(); drawMap(); if (active === 'grid') showGrid(); if (active === 'site') showSite(); }));
  byId('show-grid').addEventListener('click', showGrid);
  byId('show-site').addEventListener('click', showSite);
  byId('headline').textContent = data.headline;
  refreshSupport();
  drawMap();
})();
