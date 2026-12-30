// Published UTF-16 postings retain literal substring semantics and visible order.
const ATLAS_SEARCH_ABI = 'atlas-substring-postings.v1';
const atlasSearchIndexes = new WeakMap();
let atlasVisibleSearch = null;
const ATLAS_SEARCH_CODE_UNITS = Object.freeze(Array.from({length:65536}, (_, unit) => unit.toString(16).padStart(4, '0')));
function atlasSearchGrams(text, sizes = [1, 2, 3]) {
  let encoded = '';
  for (let i = 0; i < text.length; i++) encoded += ATLAS_SEARCH_CODE_UNITS[text.charCodeAt(i)];
  const result = new Set();
  for (const size of sizes) for (let i = 0; i + size * 4 <= encoded.length; i += 4) result.add(encoded.slice(i, i + size * 4));
  return result;
}
function atlasRestoredPostingFactory(rows) {
  // Registration freezes this exact dictionary; establish its immutable proof once.
  const rowsAreFrozen = Object.isFrozen(rows);
  return (key, values) => {
    // Capture the original iterator once; only the private snapshot backs the view.
    if (!rowsAreFrozen || Object.getOwnPropertyDescriptor(rows, key)?.value !== values || !Array.isArray(values) || !Object.isFrozen(values) || Object.getPrototypeOf(values) !== Array.prototype || Object.hasOwn(values, Symbol.iterator)) return new Set(values);
    const snapshot = [...values], iterator = Array.prototype[Symbol.iterator];
    for (let i = 0; i < snapshot.length; i++) {
      if (typeof snapshot[i] !== 'string' || (i > 0 && snapshot[i - 1] >= snapshot[i])) return new Set(snapshot);
    }
    Object.freeze(snapshot);
    return Object.freeze({
      size:snapshot.length,
      has(value) {
        if (typeof value !== 'string') return false;
        let low = 0, high = snapshot.length;
        while (low < high) {
          const middle = low + Math.floor((high - low) / 2), candidate = snapshot[middle];
          if (candidate === value) return true;
          if (candidate < value) low = middle + 1;
          else high = middle;
        }
        return false;
      },
      [Symbol.iterator]() { return iterator.call(snapshot); }
    });
  };
}
function atlasRememberRestoredSearch(index, derivedPostings) {
  // Only the owned document decoder calls this after deriving and checking every
  // posting. Freeze that exact input so later layer validation can reuse it.
  const rows = index.text_search_index, docs = new Map(), postings = new Map();
  for (const [key, row] of Object.entries(rows)) {
    Object.freeze(row);
    if (!key.startsWith('p:')) docs.set(key, row);
  }
  Object.freeze(rows);
  const membershipFor = atlasRestoredPostingFactory(rows);
  for (const [key, values] of Object.entries(derivedPostings)) postings.set(key, membershipFor(key, values));
  atlasSearchIndexes.set(index, {restored:{rows, docs, postings}});
}
function atlasPublishedSearch(index, layers) {
  if (!index || typeof index !== 'object') staticAtlasFailure('published search index is missing');
  const cached = atlasSearchIndexes.get(index);
  if (index.search_index_abi !== ATLAS_SEARCH_ABI || !index.text_search_index || typeof index.text_search_index !== 'object' || Array.isArray(index.text_search_index)) staticAtlasFailure('search index ABI or object is invalid');
  const restored = cached?.restored?.rows === index.text_search_index ? cached.restored : null;
  if (!Array.isArray(layers)) staticAtlasFailure('search layer metadata is missing');
  const metadata = new Map();
  for (const row of layers) {
    if (!row || typeof row !== 'object') staticAtlasFailure('search layer shape is invalid');
    if (row.layer_kind !== 'point') continue;
    if (!Number.isSafeInteger(row.layer_index) || row.layer_index < 0 || metadata.has(row.layer_index) || !Number.isSafeInteger(row.feature_count) || row.feature_count < 0 || !row.layer || typeof row.layer.key !== 'string' || !row.layer.key) staticAtlasFailure('search layer membership is invalid');
    metadata.set(row.layer_index, row);
  }
  if ([...metadata.keys()].sort((a,b)=>a-b).some((value,i)=>value!==i)) staticAtlasFailure('search layer membership is incomplete');
  const layerIdentity = JSON.stringify([...metadata].sort(([a],[b])=>a-b).map(([i,row])=>[i,row.feature_count,row.layer.key]));
  if (cached?.published && cached.rows === index.text_search_index && cached.layerIdentity === layerIdentity) return cached.published;
  const docs = restored?.docs ?? new Map(), postings = restored?.postings ?? new Map(), expected = new Map();
  for (const [key, row] of Object.entries(index.text_search_index)) {
    if (key.startsWith('p:')) continue;
    if (!row || typeof row !== 'object' || Array.isArray(row) || Object.keys(row).sort().join(',') !== 'feature_index,layer_index,layer_key,record_id,text' || !Number.isSafeInteger(row.layer_index) || !Number.isSafeInteger(row.feature_index) || row.feature_index < 0 || typeof row.text !== 'string') staticAtlasFailure('search document shape is invalid');
    const layer = metadata.get(row.layer_index);
    if (!layer || row.layer_key !== layer.layer.key || row.feature_index >= layer.feature_count || key !== `d:${row.layer_index}:${row.feature_index}`) staticAtlasFailure('search document representation is foreign');
    if (!restored) {
      docs.set(key, row);
      for (const gram of atlasSearchGrams(row.text)) {
        const posting = expected.get('p:' + gram) || [];
        posting.push(key); expected.set('p:' + gram, posting);
      }
    }
  }
  for (const layer of metadata.values()) for (let i = 0; i < layer.feature_count; i++) if (!docs.has(`d:${layer.layer_index}:${i}`)) staticAtlasFailure('search document membership is incomplete');
  if (!restored) {
    for (const [key, value] of Object.entries(index.text_search_index)) {
      if (!key.startsWith('p:')) continue;
      const wanted = expected.get(key);
      if (!Array.isArray(value) || !wanted || JSON.stringify(value) !== JSON.stringify(wanted.sort())) staticAtlasFailure('search posting membership differs');
      postings.set(key, new Set(value));
    }
    if (postings.size !== expected.size) staticAtlasFailure('search posting membership is incomplete');
  }
  if (!restored) {
    for (const row of Object.values(index.text_search_index)) Object.freeze(row);
    Object.freeze(index.text_search_index);
  }
  const result = {docs, postings};
  atlasSearchIndexes.set(index, {restored, rows:index.text_search_index, layerIdentity, published:result});
  return result;
}
function atlasSearchText(layer, feature, timeLabel) {
  return `${feature.title || ''} ${feature.subtitle || ''} ${feature.country || ''} ${layer.label || ''} ${timeLabel(feature)}`.toLowerCase();
}
function atlasSearchIdentifiers(feature) {
  const identifiers = new Map();
  const add = (label, value) => {
    if (typeof value !== 'string' || !value.trim()) return;
    const identifier = value.trim();
    const key = identifier.toLowerCase();
    if (!identifiers.has(key)) identifiers.set(key, {label, value:identifier});
  };
  for (const field of ['sample_record_ids', 'sample_ids']) {
    if (Array.isArray(feature[field])) {
      for (const value of feature[field]) add('Sample identifier', value);
    }
  }
  add('Sample accession', feature.archive_native_sample_id);
  add('Record identifier', feature.record_id);
  return identifiers;
}
function atlasSearchIdentifierKeys(key, label) {
  // Curated ENA sample IDs carry their accession as the final segment.
  const accession = label === 'Sample identifier' &&
    /^[^:]+:sample:prj(?:eb|na|db)\d+:((?:samea|samn|samd)\d+)$/.exec(key)?.[1];
  return accession ? [key, accession] : [key];
}
function atlasMatchingIdentifiers(feature, query) {
  return [...atlasSearchIdentifiers(feature)].flatMap(([key, identifier]) =>
    atlasSearchIdentifierKeys(key, identifier.label).includes(query) ? [identifier] : []
  );
}
function atlasPrepareVisibleSearch(published, entries, keyFor, timeLabel) {
  const visible = new Map(), fallback = [], identifierIndex = new Map();
  let normalizationFallbackCount = 0, runtimeRepresentationCount = 0, focalCount = 0;
  entries.forEach((entry, order) => {
    if (!entry.neighborContext) focalCount++;
    const key = keyFor(entry.feature), text = atlasSearchText(entry.layer, entry.feature, timeLabel);
    const row = {entry, order, text};
    const identifierKeys = new Set();
    for (const [identifier, {label}] of atlasSearchIdentifiers(entry.feature)) {
      for (const lookupKey of atlasSearchIdentifierKeys(identifier, label)) identifierKeys.add(lookupKey);
    }
    for (const lookupKey of identifierKeys) {
      const matches = identifierIndex.get(lookupKey);
      if (matches) matches.push(row);
      else identifierIndex.set(lookupKey, [row]);
    }
    if (key === undefined) {
      fallback.push(row); runtimeRepresentationCount++; return;
    }
    const doc = published.docs.get(key);
    if (!doc || doc.layer_key !== entry.layer.key || JSON.stringify(doc.record_id) !== JSON.stringify(entry.feature.record_id ?? null)) staticAtlasFailure('visible search representation differs');
    if (visible.has(key)) staticAtlasFailure('visible search representation is duplicated');
    visible.set(key, row);
    if (text !== doc.text) { fallback.push(row); normalizationFallbackCount++; }
  });
  return {published, visible, fallback, identifierIndex, normalizationFallbackCount, runtimeRepresentationCount, focalCount, neighborCount:entries.length - focalCount};
}
function atlasLookupSearchSummary(state, query) {
  const grams = [...atlasSearchGrams(query, [Math.min(3, query.length)])];
  const postings = grams.map(gram => state.published.postings.get('p:' + gram) || new Set()).sort((a, b) => a.size - b.size);
  const results = new Map();
  for (const row of state.identifierIndex?.get(query) || []) results.set(row.order, row);
  for (const key of postings[0] || []) {
    const row = state.visible.get(key);
    if (!row || !postings.every(posting => posting.has(key))) continue;
    if (row.text.includes(query)) results.set(row.order, row);
  }
  // Only explicitly detected JS/Python text differences and runtime-only views scan.
  for (const row of state.fallback) if (row.text.includes(query)) results.set(row.order, row);
  const ordered = [...results.values()].sort((a, b) => a.order - b.order);
  return {total:ordered.length, matches:ordered.slice(0, 12).map(row => row.entry)};
}
function atlasLookupSearch(state, query) { return atlasLookupSearchSummary(state, query).matches; }
function atlasSearchDeclared() {
  const compatibility = STATIC_ATLAS_BOOTSTRAP.compatibility || {};
  if (!Object.hasOwn(compatibility, 'search_index_abi')) return false;
  if (compatibility.search_index_abi !== ATLAS_SEARCH_ABI) staticAtlasFailure('unsupported search ABI');
  return true;
}
function preparePublishedSearch(entries = visiblePointEntries) {
  if (STATIC_ATLAS_INLINE || !atlasSearchDeclared()) {
    atlasVisibleSearch = null; return;
  }
  atlasVisibleSearch = null;
  const index = STATIC_ATLAS_CHUNKS.indexes;
  for (const field of ['scope_slug', 'version', 'build_id']) {
    if (typeof STATIC_ATLAS_BOOTSTRAP[field] !== 'string' || index?.[field] !== STATIC_ATLAS_BOOTSTRAP[field] || STATIC_ATLAS_CHUNKS.provenance?.[field] !== STATIC_ATLAS_BOOTSTRAP[field]) staticAtlasFailure(`search ${field} differs from the selected publication`);
  }
  const published = atlasPublishedSearch(index, STATIC_ATLAS_CHUNKS.provenance.layers);
  atlasVisibleSearch = atlasPrepareVisibleSearch(published, entries, feature => staticAtlasSearchFeatureKeys.get(feature), featureTimeLabel);
  searchCount.dataset.normalizationFallbackCount = String(atlasVisibleSearch.normalizationFallbackCount);
  searchCount.dataset.runtimeRepresentationCount = String(atlasVisibleSearch.runtimeRepresentationCount);
}
function publishedSearchSummary(query, entries = visiblePointEntries) {
  if (STATIC_ATLAS_INLINE || !atlasSearchDeclared()) {
    const matches = entries.filter(({layer, feature}) => atlasSearchText(layer, feature, featureTimeLabel).includes(query) || atlasMatchingIdentifiers(feature, query).length);
    return {total:matches.length, matches:matches.slice(0, 12)};
  }
  if (!atlasVisibleSearch && !visiblePointEntries.length) return {total:0, matches:[]};
  if (!atlasVisibleSearch) staticAtlasFailure('published search selection is not prepared');
  return atlasLookupSearchSummary(atlasVisibleSearch, query);
}
function publishedSearchResults(query, entries = visiblePointEntries) { return publishedSearchSummary(query, entries).matches; }

function publishedSearchCounts(entries = visiblePointEntries) {
  if (STATIC_ATLAS_INLINE || !atlasSearchDeclared()) {
    const focalCount = entries.filter(({neighborContext}) => !neighborContext).length;
    return {focalCount, neighborCount:entries.length - focalCount};
  }
  if (!atlasVisibleSearch && !visiblePointEntries.length) return {focalCount:0,neighborCount:0};
  if (!atlasVisibleSearch) staticAtlasFailure('published search selection is not prepared');
  return atlasVisibleSearch;
}
