// Compare supplied canonical endpoints with relation-owned source identities.
function relationEndpointMatches(edge, side) {
  const event = edge[`${side}_event`];
  if (event === undefined || event === null) return true;
  if (typeof event !== 'object' || Array.isArray(event)) return false;
  return event.event_id === edge[`${side}_event_id`]
    && event.site_id === edge[`${side}_site_id`]
    && (edge[`${side}_record_id`] === undefined
      || (typeof edge[`${side}_record_id`] === 'string' && edge[`${side}_record_id`].length > 0
        && event.source_record_id === edge[`${side}_record_id`]))
    && event.resolution === edge.resolution && event.feature_key === edge.feature_key
    && (edge[`${side}_country_code`] === undefined || event.country_code === edge[`${side}_country_code`])
    && (event.temporal_contract_version === undefined || event.temporal_contract_version === edge.temporal_contract_version);
}
