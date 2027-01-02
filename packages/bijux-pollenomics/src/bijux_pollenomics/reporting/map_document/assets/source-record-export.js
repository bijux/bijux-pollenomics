function sourcePollenTableAvailable(table) {
  return Boolean(table && typeof table === 'object' && table.status !== 'unavailable'
    && Array.isArray(table.fields) && Array.isArray(table.records)
    && Number.isInteger(table.record_count) && table.record_count === table.records.length);
}

function sourcePollenExportAvailable(focus) {
  const tabs = focus?.detailTabs;
  const overview = tabs?.overview;
  const siteMatches = !overview || !Object.hasOwn(overview, 'site_id')
    || (typeof overview.site_id === 'string' && overview.site_id.length > 0
      && overview.site_id.trim() === overview.site_id && overview.site_id === focus?.recordId);
  return Boolean(focus?.kind === 'point' && focus.recordId && siteMatches
    && sourcePollenTableAvailable(tabs?.pollen_composition)
    && ['sample_id', 'source_value', 'source_unit'].every(field => tabs.pollen_composition.fields.includes(field))
    && sourcePollenTableAvailable(tabs?.chronology)
    && (tabs.chronology.fields.includes('comparability_status') || Object.prototype.hasOwnProperty.call(tabs.chronology.common_fields || {}, 'comparability_status'))
    && sourcePollenTableAvailable(tabs?.samples?.samples)
    && tabs.samples.samples.fields.includes('sample_id')
    && tabs?.provenance && tabs.provenance.status !== 'unavailable');
}

function sourcePollenRecordFilename(recordId) {
  return `${String(recordId).replace(/[^A-Za-z0-9._-]+/g, '-')}.pollen-series.json`;
}

function animalSampleLookup(feature) {
  // The normalized animal producer owns this namespace-to-sample relationship.
  if (typeof feature?.sample_namespace !== 'string'
    || !/^[a-z0-9_]+:sample_locality$/.test(feature.sample_namespace)
    || !Array.isArray(feature.sample_record_ids) || !Array.isArray(feature.sample_ids)
    || !Array.isArray(feature.sample_chronologies)) return new Map();
  const prefix = feature.sample_namespace.replace(/:sample_locality$/, ':sample:');
  const counts = rows => rows.reduce((result, id) => result.set(id, (result.get(id) || 0) + 1), new Map());
  const stableCounts = counts(feature.sample_record_ids), sourceCounts = counts(feature.sample_ids);
  const supportCounts = counts(feature.sample_chronologies.map(support => support?.sample_id));
  const result = new Map();
  for (const support of feature.sample_chronologies) {
    const id = support?.sample_id;
    if (!(support?.schema_version === 'adna-sample-chronology-support.v1'
      && typeof id === 'string' && id && id === id.trim()
      && /^[\x21-\x7e]+$/.test(id)
      && support.chronology && typeof support.chronology === 'object' && !Array.isArray(support.chronology)
      && typeof support.source_release === 'string' && support.source_release.trim()
      && typeof support.provenance_path === 'string' && support.provenance_path.trim()
      && typeof support.provenance_locator === 'string' && support.provenance_locator.trim()
      && sourceCounts.get(id) === 1 && supportCounts.get(id) === 1)) continue;
    const stableId = `${prefix}${id.toLowerCase()}`;
    if (stableCounts.get(stableId) !== 1) continue;
    // Case-folding two native IDs cannot choose one support by iteration order.
    if (result.has(stableId)) result.set(stableId, null);
    else result.set(stableId, support);
  }
  return result;
}

function animalSampleDetail(feature, stableId) {
  if (typeof stableId !== 'string' || !stableId || stableId !== stableId.trim()) return null;
  return animalSampleLookup(feature).get(stableId) || null;
}

function animalArchiveSampleAccession(support) {
  if (typeof support?.sample_id !== 'string' || typeof support?.source_release !== 'string') return null;
  const match = /^(PRJ(?:EB|NA|DB)\d+):(SAMEA\d+)$/i.exec(support.sample_id);
  return match && match[1].toUpperCase() === support.source_release.toUpperCase() ? match[2].toUpperCase() : null;
}

function animalMatchedSampleIds(feature, identifiers) {
  if (!Array.isArray(identifiers) || !Array.isArray(feature?.sample_record_ids)) return [];
  const values = new Set(identifiers.map(row => row?.value).filter(value => typeof value === 'string'));
  const lookup = animalSampleLookup(feature);
  return feature.sample_record_ids.filter(stableId => {
    const support = lookup.get(stableId);
    return support && (values.has(stableId) || values.has(support.sample_id));
  });
}

function sourceRecordFocusFromHash(params, allowedTabs) {
  const layerKey = params.get('focus_layer');
  const featureKey = params.get('focus_feature');
  const recordId = params.get('focus_record');
  if (!layerKey || !featureKey || !recordId) return null;
  const tab = params.get('focus_tab');
  const sampleRecordId = params.get('focus_sample');
  return { kind: 'point', layerKey, featureKey, recordId, tab: allowedTabs.includes(tab) ? tab : 'overview',
    ...(sampleRecordId && sampleRecordId.length <= 512 && sampleRecordId === sampleRecordId.trim() ? {sampleRecordId} : {}) };
}

function writeSourceRecordFocusHash(params, focus, tab) {
  if (focus?.kind !== 'point' || !focus.layerKey || !focus.featureKey || !focus.recordId) return;
  params.set('focus_layer', focus.layerKey);
  params.set('focus_feature', focus.featureKey);
  params.set('focus_record', focus.recordId);
  if (typeof focus.sampleRecordId === 'string' && focus.sampleRecordId && focus.sampleRecordId.length <= 512
    && focus.sampleRecordId === focus.sampleRecordId.trim()) params.set('focus_sample', focus.sampleRecordId);
  if (tab !== 'overview') params.set('focus_tab', tab);
}
