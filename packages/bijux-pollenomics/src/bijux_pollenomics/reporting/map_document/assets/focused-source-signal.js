// Bind a clicked source facet to native observations, never accepted taxonomy.
function sourceSignalMatchesDetails(tabs, signal) {
  return [[signal?.record_id,tabs?.overview?.site_id],
    [signal?.source_snapshot_id,tabs?.provenance?.source_snapshot_id],
    [signal?.build_id,tabs?.provenance?.build_id]]
    .every(([left,right]) => typeof left === 'string' && left.length && left.trim() === left && left === right);
}
function pollenFocusedSignalData(tabs, signal) {
  const empty = (status, reason) => ({status,reason,groupKeys:[],matches:[],observationIds:[],unmatchedVariableIds:[],ambiguousObservationIds:[],matchBasisCounts:{},defaultAnchorKey:null,anchorStatus:'unavailable'});
  const text = value => typeof value === 'string' && value.trim() ? value.trim() : null;
  if (signal?.semantic_role === 'native_charcoal_source_context') {
    const source = sourceDetailContext()?.charcoalSignal?.(tabs,signal);
    if (source?.status !== 'matched') return empty('unavailable',source?.reason || 'Native CHAR source context is loading or unavailable.');
    const native = pollenObservationDiagramData(tabs);
    if (native.status !== 'available') return empty('unavailable','Native observation tables are unavailable.');
    const matches = native.groups.map(group => ({groupKey:group.key,observationIds:group.rows
      .filter(row => row.observation.observation_id === signal.observation_id).map(row => row.observation.observation_id)})).filter(match => match.observationIds.length);
    if (matches.length !== 1) return {...empty('unplottable','The exact native CHAR observation has no drawable reported numeric value. Its literal value and detection state remain in Overview and the source table; choose any other plot anchor explicitly.'),matchBasisCounts:{exact_native_charcoal_observation:1}};
    return {...empty('matched','One exact native CHAR observation; no pollen or fire inference.'),matches,
      groupKeys:[matches[0].groupKey],observationIds:[signal.observation_id],
      matchBasisCounts:{exact_native_charcoal_observation:1},defaultAnchorKey:matches[0].groupKey,anchorStatus:'compatible'};
  }
  if (!signal) return empty('unavailable','No source map signal is selected.');
  if (signal.source_family !== 'neotoma' || signal.semantic_role !== 'source_chronology_context'
    || tabs?.overview?.source_family !== 'neotoma') return empty('unavailable','This map feature has no supported native source facet.');
  if (!sourceSignalMatchesDetails(tabs, signal) || !signal.source_record_id
    || text(signal.source_record_id) !== signal.source_record_id) return empty('unavailable','Selected feature and detail source identities do not agree.');
  const ids = signal.source_variable_ids, taxon = signal.source_taxon_id, code = signal.source_ecological_code;
  const taxonMode = signal.node_level === 'source_taxon', codeMode = signal.node_level === 'source_ecological_code';
  if (signal.node_level === 'source_sample_presence') return empty('unavailable','Sample presence does not select one native taxon or ecological code.');
  if (!Array.isArray(ids) || ids.some(id => !text(id) || id !== text(id)) || new Set(ids).size !== ids.length
    || !text(signal.source_unit) || signal.source_unit !== text(signal.source_unit)
    || !(taxonMode && ids.length && code === null && ((Number.isSafeInteger(taxon) && taxon >= 0) || text(taxon))
      || codeMode && !ids.length && taxon === null && text(code) && code === text(code))) return empty('unavailable','Selected source facet fields are incomplete or contradictory.');
  const requestedIds = new Set(ids);
  if (!Object.hasOwn(signal,'contributor_identity'))
    return empty('unavailable','This retained feature does not carry contributor identities; no source marks are selected.');
  let contributorIds = null;
  if (Object.hasOwn(signal,'contributor_identity')) {
    const witness = signal.contributor_identity;
    if (!witness || witness.profile !== 'source-observation-ids.v1' || !Array.isArray(witness.observation_ids)
      || witness.observation_ids.length !== signal.observation_denominator
      || witness.observation_ids.some(id => !text(id) || text(id) !== id)
      || new Set(witness.observation_ids).size !== witness.observation_ids.length)
      return empty('unavailable','The selected node contributor identity is invalid.');
    contributorIds = new Set(witness.observation_ids);
  }
  try {
    const native = pollenObservationDiagramData(tabs);
    if (native.status !== 'available') return empty('unavailable','Native observation tables are unavailable.');
    const variables = pollenDepthTableRows(tabs.pollen_composition.variables,['variable_id','source_semantics']);
    const raw = pollenDepthTableRows(tabs.pollen_composition,['observation_id','sample_id','variable_id','source_taxon_id','source_unit','source_ecological_group','source_element','source_element_type','source_value','detection_status']);
    const samples = pollenDepthTableRows(tabs.samples?.samples,['sample_id']);
    const index = (rows,field) => { const result=new Map(); for(const row of rows){if(!result.has(row[field]))result.set(row[field],[]);result.get(row[field]).push(row);}return result; };
    const byVariable=index(variables,'variable_id'),byObservation=index(raw,'observation_id'),bySample=index(samples,'sample_id');
    const basis = new Map(), ambiguous = new Set();
    for (const row of raw) {
      if (row.sample_id !== signal.source_record_id || row.source_unit !== signal.source_unit || (taxonMode && !requestedIds.has(row.variable_id))) continue;
      if (contributorIds !== null && !contributorIds.has(row.observation_id)) continue;
      if (text(row.source_element_type) !== 'pollen' || text(row.detection_status) !== 'reported_value'
        || !pollenDepthFinite(row.source_value) || row.source_value <= 0) continue;
      const element = text(row.source_element);
      if (element !== null && element.toLowerCase() !== 'pollen') continue;
      const matches = byVariable.get(row.variable_id) || [];
      let matchBasis = '';
      if (taxonMode) {
        if (row.source_taxon_id !== taxon) continue;
        matchBasis = 'exact_variable_taxon_unit';
      } else {
        const rawCode = text(row.source_ecological_group);
        if (rawCode !== null) {
          if (rawCode !== code) continue;
          matchBasis = 'raw_source_code';
        } else {
          const codes = new Set(matches.flatMap(variable => Array.isArray(variable.source_semantics)
            ? variable.source_semantics.map(item => text(item?.source_ecological_group)).filter(value => value !== null) : []));
          if (!codes.has(code)) continue;
          if (codes.size !== 1) { ambiguous.add(row.observation_id); continue; }
          matchBasis = 'unique_variable_source_code';
        }
      }
      if (matches.length !== 1 || byObservation.get(row.observation_id).length !== 1
        || (bySample.get(row.sample_id) || []).length !== 1) { ambiguous.add(row.observation_id); continue; }
      basis.set(row.observation_id,matchBasis);
    }
    const matches = native.groups.map(group => ({groupKey:group.key,observationIds:group.rows.filter(row => basis.has(row.observation.observation_id)).map(row => row.observation.observation_id)})).filter(match => match.observationIds.length);
    const groupKeys = matches.map(match => match.groupKey), groupKeySet = new Set(groupKeys), observationIds = matches.flatMap(match => match.observationIds);
    if (!Number.isSafeInteger(signal.observation_denominator) || signal.observation_denominator < 1)
      return empty('unavailable','The selected node has no valid contributor count.');
    if (new Set(observationIds).size !== observationIds.length || observationIds.length > signal.observation_denominator)
      return empty('unavailable','Native drawable contributors do not agree with the selected node count; no source marks are selected.');
    const matchedGroups = native.groups.filter(group => groupKeySet.has(group.key));
    const matchedVariables = new Set(matchedGroups.map(group => group.identity[2]));
    const unmatchedVariableIds = ids.filter(id => !matchedVariables.has(id));
    const matchBasisCounts = {};
    for (const id of observationIds) { const value=basis.get(id); matchBasisCounts[value]=(matchBasisCounts[value] || 0)+1; }
    const status = !matches.length ? ambiguous.size ? 'ambiguous' : 'unmatched'
      : ambiguous.size || unmatchedVariableIds.length || observationIds.length !== signal.observation_denominator ? 'partial' : 'matched';
    const contexts = new Set(matchedGroups.map(group => JSON.stringify(group.identity.filter((_,index) => index !== 2 && index !== 3 && index !== 14))));
    const reason = observationIds.length !== signal.observation_denominator
      ? 'Drawable matches do not cover the selected node contributor count.'
      : contributorIds !== null ? 'Drawable observations match the selected node contributor identities.'
      : 'Matching counts do not authenticate individual contributor identities.';
    return {status,reason,groupKeys,matches,observationIds,unmatchedVariableIds,ambiguousObservationIds:[...ambiguous],matchBasisCounts,
      defaultAnchorKey:status === 'matched' && contexts.size === 1 ? groupKeys[0] : null,
      anchorStatus:contexts.size > 1 ? 'ambiguous_measurement_context' : contexts.size === 1 ? 'compatible' : 'unavailable'};
  } catch (error) {
    return empty('unavailable','Source signal tables could not be decoded consistently.');
  }
}
function renderSourceSignalScope(signal, activeCountrySelection) {
  const text = value => escapeHtml(pollenDepthText(value));
  const countries = Array.isArray(activeCountrySelection)
    && activeCountrySelection.every(value => typeof value === 'string' && value.trim() === value && value.length)
    && new Set(activeCountrySelection).size === activeCountrySelection.length
    ? activeCountrySelection.length ? activeCountrySelection.join(', ') : 'none selected'
    : 'not supplied';
  const sourceContext = signal?.source_family === 'neotoma' && ['source_chronology_context','native_charcoal_source_context'].includes(signal?.semantic_role);
  return `<details><summary>Source scope</summary><dl style="overflow-wrap:anywhere"><dt>Identity</dt><dd>Node: <code>${text(signal?.node_id)}</code>; feature key: <code>${text(signal?.feature_key)}</code>; resolution: ${text(signal?.node_level)}.</dd><dt>Geography</dt><dd>Source country: ${text(signal?.country)}. Active map countries: ${text(countries)}. Separate scopes.</dd><dt>Map chronology</dt><dd>Chronology: <code>${text(signal?.chronology_id)}</code>; claim: <code>${text(signal?.chronology_claim_id)}</code>; selection posture: ${text(signal?.chronology_selection_posture)}. Not the source-age axis.</dd><dt>Propagation</dt><dd>Candidate status: ${text(signal?.candidate_generation_status)}; refusal: ${text(signal?.candidate_refusal_reason)}; propagation eligible: ${text(signal?.propagation_eligible)}.</dd><dt>Scenario</dt><dd>${sourceContext ? 'Not applicable: source context, no relation scenario or analysis selected.' : 'Unknown for this source.'}</dd><dt>Admission</dt><dd>Scientific events: admitted/indeterminate/refused counts unavailable. Native joins do not establish scientific admission, taxonomy or chronology.</dd></dl></details>`;
}
function renderSourceChronologyDiagram(tabs, signal, countries) {
  return (signal?.source_family === 'neotoma' && ['source_chronology_context','native_charcoal_source_context'].includes(signal.semantic_role)
    && tabs?.overview?.source_family === 'neotoma' && sourceSignalMatchesDetails(tabs, signal)
    ? renderSourceSignalScope(signal, countries) : '')
    + renderAgeDepthDiagram(tabs);
}
function renderPollenFocusedSignal(tabs, signal, data = pollenFocusedSignalData(tabs,signal), activeCountrySelection = null) {
  const text = value => escapeHtml(pollenDepthText(value));
  const label = signal?.semantic_role === 'native_charcoal_source_context' ? `literal CHAR observation ${pollenDepthText(signal.observation_id)}`
    : signal?.node_level === 'source_taxon' ? `native taxon ${pollenDepthText(signal.source_taxon_id)}; variables ${pollenDepthText(signal.source_variable_ids)}`
    : signal?.node_level === 'source_ecological_code' ? `literal source code ${pollenDepthText(signal.source_ecological_code)}`
    : signal?.node_level === 'source_sample_presence' ? 'sample presence; no selected taxon or ecological code' : 'source facet unavailable';
  return `<section data-pollen-focused-signal="${data.status}"><p><strong>Selected map signal:</strong> ${signal ? text(label) : 'none'}; source sample ${text(signal?.source_record_id)}. ${text(data.reason)} ${data.observationIds.length} drawable observations; ${data.groupKeys.length} matching native groups. ${data.unmatchedVariableIds.length} requested variables have no drawable match; ${data.ambiguousObservationIds.length} ambiguous observation IDs/codes. Basis: ${signal?.semantic_role === 'native_charcoal_source_context' ? `${data.matchBasisCounts.exact_native_charcoal_observation || 0} exact native CHAR observation` : `${data.matchBasisCounts.exact_variable_taxon_unit || 0} variable/taxon/unit; ${data.matchBasisCounts.raw_source_code || 0} raw code; ${data.matchBasisCounts.unique_variable_source_code || 0} unique variable code`}. ${data.anchorStatus === 'ambiguous_measurement_context' ? 'Different contexts; choose an explicit anchor.' : ''} Manual anchors leave the selected signal unchanged. Groups may contain other observations.</p>${renderSourceSignalScope(signal,activeCountrySelection)}</section>`;
}
