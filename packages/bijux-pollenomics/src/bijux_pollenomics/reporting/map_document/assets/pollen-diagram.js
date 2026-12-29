// Display exact native observations; never infer pollen percentages or vegetation.
function pollenDepthTableRows(table, fields) {
  if (!detailTableShape(table) || table.record_count !== table.records.length
    || new Set(table.fields).size !== table.fields.length
    || fields.some(field => !table.fields.includes(field))) throw new Error('native_value_table_unavailable');
  return table.records.map(row => decodeDetailTableRow(table, row));
}
function pollenDepthFinite(value) {
  return typeof value === 'number' && Number.isFinite(value);
}
function pollenDepthText(value) {
  return value === null || value === undefined || value === '' ? 'not supplied'
    : typeof value === 'object' ? JSON.stringify(value) : String(value);
}
function pollenDepthReasonText(reason) {
  return ({
    native_observation_depth_tables_not_available:'this source has no supported observation and depth tables',
    encoded_native_observation_table_invalid:'the source tables could not be decoded consistently',
    ambiguous_observation_identity:'observation identities are missing or repeated',
    sample_identity_unavailable:'samples are missing or have ambiguous identities',
    sample_source_relation_unavailable:'sample dataset or collection identities are unavailable',
    variable_identity_unavailable:'taxon-derived variable keys are missing or ambiguous',
    source_taxon_identity_mismatch:'observation and grouped variable taxon identities disagree',
    source_depth_not_numeric:'source depth is missing or not a finite number',
    source_value_not_reported:'the source value is missing, null or not reported',
    source_value_not_numeric:'the reported value is missing or not a finite number',
    source_unit_unavailable:'source measurement units are unavailable',
    source_count_not_nonnegative_exact_integer:'reported counts are negative, fractional or beyond exact integer precision',
    source_variable_provenance_invalid:'the source-variable provenance is malformed',
    selected_native_source_group_not_available:'the selected native source group is unavailable',
  })[reason] || 'source values cannot be displayed consistently';
}
function pollenDepthDiagramData(tabs) {
  return pollenObservationDiagramData(tabs, true);
}
function pollenVariableDimension(provenance, field) {
  if (provenance === null) return ['source_payload_unavailable'];
  return Object.hasOwn(provenance,field) ? ['reported',provenance[field]] : ['not_supplied_by_source'];
}
function pollenVariableDimensionText(value) {
  if (value === undefined) return 'not available in this document';
  if (value?.[0] === 'reported') return JSON.stringify(value[1]);
  return ({not_in_compact_document:'not available in this document',
    source_payload_unavailable:'source payload unavailable',
    not_supplied_by_source:'not supplied by source'})[value?.[0]] || 'unavailable';
}
function pollenSourceNameDimension(provenance) {
  if (provenance == null) return ['not_in_compact_document'];
  if (!Object.hasOwn(provenance,'source_reported_name_status')) {
    return Object.hasOwn(provenance,'variablename') ? null : ['not_in_compact_document'];
  }
  const status = provenance.source_reported_name_status;
  if (status === 'reported' && Object.hasOwn(provenance,'variablename')) return ['reported',provenance.variablename];
  if (status === 'not_provided_by_source' && !Object.hasOwn(provenance,'variablename')) return ['not_supplied_by_source'];
  return null;
}
function pollenSourceName(group) {
  const name = group.sourceName;
  if (name?.[0] === 'reported') return `source-reported name: ${JSON.stringify(name[1])}`;
  if (name?.[0] === 'not_supplied_by_source') return 'source-reported name not supplied';
  return `${pollenDepthText(group.variable.source_reported_name)} (canonical variable representative; observation name unavailable)`;
}
// Source identity and measurement qualification is independent of the display axis.
function pollenObservationDiagramData(tabs, requireDepth = false) {
  const unavailable = reason => ({status:'unavailable', reason, groups:[], total:0, omitted:{}});
  if (tabs?.overview?.source_family !== 'neotoma') return unavailable('native_observation_depth_tables_not_available');
  try {
    const samples = pollenDepthTableRows(tabs.samples?.samples,
      ['sample_id','collection_unit_id','dataset_id','source_depth']);
    const observations = pollenDepthTableRows(tabs.pollen_composition, [
      'observation_id','sample_id','variable_id','source_taxon_id','source_value',
      'source_unit','source_denominator','denominator_status','detection_status',
      'source_context','source_element','source_element_type','unit_family',
    ]);
    const variables = pollenDepthTableRows(tabs.pollen_composition.variables,
      ['variable_id','source_taxon_id','source_reported_name','source_semantics']);
    const index = (rows, field) => {
      const result = new Map();
      for (const row of rows) {
        if (!result.has(row[field])) result.set(row[field], []);
        result.get(row[field]).push(row);
      }
      return result;
    };
    const bySample = index(samples, 'sample_id'), byVariable = index(variables, 'variable_id');
    const byObservation = index(observations, 'observation_id');
    const groups = new Map(), omitted = {};
    const omit = reason => { omitted[reason] = (omitted[reason] || 0) + 1; };
    for (const observation of observations) {
      if (typeof observation.observation_id !== 'string' || !observation.observation_id
        || byObservation.get(observation.observation_id).length !== 1) { omit('ambiguous_observation_identity'); continue; }
      const matchingSamples = bySample.get(observation.sample_id) || [];
      if (typeof observation.sample_id !== 'string' || !observation.sample_id
        || matchingSamples.length !== 1) { omit('sample_identity_unavailable'); continue; }
      const sample = matchingSamples[0];
      if (typeof sample.collection_unit_id !== 'string' || !sample.collection_unit_id
        || typeof sample.dataset_id !== 'string' || !sample.dataset_id) { omit('sample_source_relation_unavailable'); continue; }
      const matchingVariables = byVariable.get(observation.variable_id) || [];
      if (typeof observation.variable_id !== 'string' || !observation.variable_id
        || matchingVariables.length !== 1) { omit('variable_identity_unavailable'); continue; }
      const variable = matchingVariables[0];
      if (variable.source_taxon_id !== observation.source_taxon_id) { omit('source_taxon_identity_mismatch'); continue; }
      if (requireDepth && !pollenDepthFinite(sample.source_depth)) { omit('source_depth_not_numeric'); continue; }
      if (observation.detection_status !== 'reported_value') { omit('source_value_not_reported'); continue; }
      if (!pollenDepthFinite(observation.source_value)) { omit('source_value_not_numeric'); continue; }
      if (typeof observation.source_unit !== 'string' || !observation.source_unit.trim()) { omit('source_unit_unavailable'); continue; }
      if (observation.unit_family === 'count'
        && (!Number.isSafeInteger(observation.source_value) || observation.source_value < 0)) { omit('source_count_not_nonnegative_exact_integer'); continue; }
      const identity = [sample.collection_unit_id,sample.dataset_id,observation.variable_id,
        observation.source_taxon_id,observation.source_unit,observation.source_context,
        observation.source_element,observation.source_element_type,
        observation.source_denominator,observation.denominator_status,observation.unit_family];
      const provenance = observation.source_variable_provenance;
      if (Object.hasOwn(observation,'source_variable_provenance')) {
        if (provenance !== null && (typeof provenance !== 'object' || Array.isArray(provenance))) {
          omit('source_variable_provenance_invalid'); continue;
        }
        identity.push(...['variableid','symmetry','taphonomics'].map(field => pollenVariableDimension(provenance,field)));
      }
      const sourceName = pollenSourceNameDimension(provenance);
      if (!sourceName) { omit('source_variable_provenance_invalid'); continue; }
      if (sourceName[0] !== 'not_in_compact_document') identity.push(sourceName);
      const key = JSON.stringify(identity);
      if (!groups.has(key)) groups.set(key, {key, identity, variable, sourceName, rows:[]});
      groups.get(key).rows.push({observation, sample:sample.sample_id, depth:sample.source_depth, value:observation.source_value});
    }
    const ordered = [...groups.values()].sort((a,b) => a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
    for (const group of ordered) {
      group.depthProfile = sourceDepthProfile(tabs,group.identity[0],group.identity[1],null,group.rows.map(row=>row.sample));
      group.rows.sort((a,b) => a.observation.observation_id < b.observation.observation_id ? -1 : a.observation.observation_id > b.observation.observation_id ? 1 : 0);
    }
    return {status:'available', reason:'', groups:ordered, total:observations.length, omitted};
  } catch (error) {
    return unavailable('encoded_native_observation_table_invalid');
  }
}
function pollenDepthScale(values, start, extent) {
  const minimum = values.reduce((a,b) => Math.min(a,b)), maximum = values.reduce((a,b) => Math.max(a,b));
  const scale = Math.max(Math.abs(minimum), Math.abs(maximum)) || 1;
  const low = minimum / scale, range = maximum / scale - low;
  return {minimum, maximum, position(value) {
    return Math.round((start + (range === 0 ? 0.5 : (value / scale - low) / range) * extent) * 1000) / 1000;
  }};
}
function pollenDepthGroupLabel(group) {
  const labels = ['collection','dataset','taxon-derived variable key','source taxon','unit','context',
    'element','element type','denominator','denominator status','unit family',
    'source-reported VariableID','symmetry','taphonomics','source-reported name'];
  return `${pollenSourceName(group)}; ` + labels.map((label,index) => {
    const value = group.identity[index];
    return `${label} ${index > 10 ? pollenVariableDimensionText(value) : JSON.stringify(value)}`;
  }).join('; ');
}

function pollenObservationPlotHtml(x, y, marks, labels) {
  const text = value => escapeHtml(pollenDepthText(value));
  const ticks = (scale, low, high, middle) => scale.minimum === scale.maximum ? [[scale.minimum,middle]] : [[scale.minimum,low],[scale.maximum,high]];
  return `<p>Keyboard: use arrow keys to inspect observations; Escape returns to the plot.</p><div class="source-diagram-plot" tabindex="0" role="region" aria-label="${text(labels.scrollLabel)}. Use arrow keys to inspect observations; press Escape to return to the plot."><svg viewBox="0 0 640 300" width="640" style="max-width:100%;height:auto;background:white" role="group" aria-labelledby="${text(labels.titleId)} ${text(labels.descriptionId)}"><title id="${text(labels.titleId)}">${text(labels.title)}</title><desc id="${text(labels.descriptionId)}">${text(labels.description)}</desc><path d="M85,30V240H595" fill="none" stroke="#64748b"/>${ticks(x,85,585,335).map(([value,cx]) => `<text x="${cx}" y="256" text-anchor="middle" font-size="12">${text(value)}</text>`).join('')}${ticks(y,40,230,135).map(([value,cy]) => `<text x="78" y="${cy+4}" text-anchor="end" font-size="12">${text(value)}</text>`).join('')}<text x="335" y="281" text-anchor="middle" font-size="12">Reported value (${text(labels.unit)})</text><text transform="translate(18 135) rotate(-90)" text-anchor="middle" font-size="12">${text(labels.verticalLabel)}</text>${marks}</svg></div>`;
}
function pollenObservationSelection(ids) {
  return new Set(Array.isArray(ids) ? ids.filter(id => typeof id === 'string' && id.length) : []);
}
function pollenObservationSelectionBox(cx, coordinates) {
  const low = Math.min(...coordinates), high = Math.max(...coordinates);
  return `<rect x="${cx-8}" y="${low-8}" width="16" height="${high-low+16}" fill="none" stroke="#0f172a" stroke-width="2" stroke-dasharray="3 2"/>`;
}
function pollenObservationSelectionCaption(rows, shown, selection) {
  const count = values => values.filter(row => selection.has(row.observation.observation_id)).length;
  return selection.size ? `<br/>${count(shown)} of ${count(rows)} aligned selected map-signal observations drawn. Dashed selection boxes mark exact observation IDs, not uncertainty or ecological admission.` : '';
}
function pollenDepthGroupHtml(group, index = null, scales = null, selectedObservationIds = []) {
  const qualification = sourceDepthProfileHtml(group.depthProfile);
  if (group.depthProfile?.refused) return `${qualification}<p>All original source observations remain in the table; no depth coordinates are compared.</p>`;
  const total = group.rows.length;
  group = {...group, rows:group.rows.filter(row => pollenDepthFinite(row.depth))};
  if (!group.rows.length) return '<p>No observations have numeric source depth. Original values remain in the source table; choose a source age axis explicitly where available.</p>';
  const text = value => escapeHtml(pollenDepthText(value));
  const suffix = Number.isSafeInteger(index) && index >= 0 ? `-${index}` : '';
  const titleId = `native-value-depth-title${suffix}`, descriptionId = `native-value-depth-description${suffix}`;
  const x = scales?.x ?? pollenDepthScale(group.rows.map(row => row.value), 85, 500);
  const y = scales?.y ?? pollenDepthScale(group.rows.map(row => row.depth), 40, 190);
  const shown = group.rows.slice(0, 500), selection = pollenObservationSelection(selectedObservationIds);
  const marks = shown.map(row => {
    const selected = selection.has(row.observation.observation_id);
    const label = `${selected ? 'Selected map-signal observation; ' : ''}${row.observation.observation_id}; sample ${row.sample}; reported value ${row.value} ${group.identity[4]}; source depth ${row.depth} (${group.depthProfile?.unit || 'unit not supplied'})`;
    return `<g role="img" tabindex="-1" data-source-observation="true"${selected ? ' data-selected-observation="true"' : ''} aria-label="${text(label)}"><title>${text(label)}</title>${selected ? pollenObservationSelectionBox(x.position(row.value),[y.position(row.depth)]) : ''}<circle cx="${x.position(row.value)}" cy="${y.position(row.depth)}" r="4" fill="#0f172a" stroke="white" stroke-width="1"/></g>`;
  }).join('');
  return `<figure style="margin:1rem 0"><figcaption><strong>${text(pollenSourceName(group))}</strong><br/>${text(pollenDepthGroupLabel(group))}<br/>Taxon grouping semantics: ${text(group.variable.source_semantics)}<br/>Denominator: ${text(group.identity[8])}; status: ${text(group.identity[9])}. ${shown.length} of ${total} individual source observations drawn; ${total-group.rows.length} lack numeric source depth; all remain in the table.${pollenObservationSelectionCaption(group.rows,shown,selection)}${qualification}</figcaption>${pollenObservationPlotHtml(x,y,marks,{titleId,descriptionId,title:'Native reported observation values versus source depth',description:'Individual source observations: depth increases downward and values rightward. Coincident observations stay separate. No ecological groups, vegetation reconstruction or calculated percentages.',unit:group.identity[4],verticalLabel:sourceDepthLabel(group.depthProfile),scrollLabel:"Scrollable native value-depth plot"})}</figure>`;
}
function renderPollenDepthDiagram(tabs, selectedGroupKey = null, renderGroup = (group, ids) => pollenDepthGroupHtml(group,null,null,ids), options = {}) {
  const data = pollenObservationDiagramData(tabs);
  const unavailable = reason => `<section aria-label="Native observation diagrams"><p>Native value-depth diagram unavailable: ${escapeHtml(pollenDepthReasonText(reason))}. Original source tables remain below.</p></section>`;
  if (data.status !== 'available') return unavailable(data.reason);
  const omitted = Object.entries(data.omitted).sort().map(([reason,count]) => `${escapeHtml(pollenDepthReasonText(reason))}: ${count}`).join('; ') || 'none';
  const plotted = data.groups.reduce((total,group) => total + group.rows.length, 0);
  const summary = `<h3>Native reported observations</h3><p>${plotted} of ${data.total} observations in ${data.groups.length} source observation groups. Not charted: ${omitted}. Source tables remain below.</p><p>Groups use the listed key/source dimensions and supplied VariableID/symmetry/taphonomics. Missing provenance is unavailable, not complete native variable identity. No counts are summed or converted to percentages; denominators are not invented; missing is not zero; no ecological classification is accepted here. Depth and age qualifications remain separate. No age conversion, interpolation, core equivalence or vegetation inference.</p>`;
  if (!data.groups.length) return `<section aria-label="Native observation diagrams">${summary}<p>No source group has drawable values.</p></section>`;
  const chosen = selectedGroupKey === null ? (options.requireExplicitAnchor ? null : data.groups[0]) : data.groups.find(group => group.key === selectedGroupKey);
  if (selectedGroupKey !== null && !chosen) return unavailable('selected_native_source_group_not_available');
  const groupOptions = data.groups.map(group => `<option value="${escapeHtml(group.key)}"${group === chosen ? ' selected="selected"' : ''}>${escapeHtml(pollenDepthGroupLabel(group))}</option>`).join('');
  return `<section aria-label="Native observation diagrams">${summary}<label for="native-value-depth-group">Source observation group</label><select id="native-value-depth-group" data-pollen-depth-group="true" style="display:block;max-width:100%">${options.requireExplicitAnchor ? `<option value=""${chosen ? '' : ' selected="selected"'}>Choose a source observation group</option>` : ''}${groupOptions}</select>${chosen ? renderGroup(chosen,options.selectedObservationIds || []) : '<p>Choose a source observation group explicitly before drawing panels. No display anchor is inferred from the selected map signal.</p>'}</section>`;
}


// One sequential focus stop per plot; marks remain individually inspectable.
function navigateSourceObservations(event) {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  const target = event.target;
  if (!(target instanceof Element)) return;
  const plot = target.closest('.source-diagram-plot');
  if (!plot) return;
  const marks = [...plot.querySelectorAll('[data-source-observation="true"]')];
  const index = marks.indexOf(target.closest('[data-source-observation="true"]'));
  if (target !== plot && index < 0) return;
  if (event.key === 'Escape' && index >= 0) {
    event.preventDefault();
    event.stopPropagation();
    plot.focus();
    return;
  }
  if (!marks.length || !['ArrowRight', 'ArrowDown', 'ArrowLeft', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
  let next;
  if (event.key === 'Home') next = 0;
  else if (event.key === 'End') next = marks.length - 1;
  else if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = index < 0 ? 0 : Math.min(index + 1, marks.length - 1);
  else next = index < 0 ? marks.length - 1 : Math.max(index - 1, 0);
  event.preventDefault();
  marks[next].focus();
}

if (typeof globalThis.document?.addEventListener === 'function') {
  globalThis.document.addEventListener('keydown', navigateSourceObservations, true);
}
