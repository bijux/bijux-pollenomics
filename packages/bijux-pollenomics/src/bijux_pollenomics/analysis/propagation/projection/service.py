"""Select and project maintained propagation results without readmitting evidence."""

from __future__ import annotations

from ..network import PropagationNetworkResult
from .geojson import candidate_geojson
from .ledger import _validate_scenario_ledger
from .selection import PropagationSelection
from .union import lower_level_union


def project_propagation_network(
    network: PropagationNetworkResult,
    *,
    selection: PropagationSelection | None = None,
) -> dict[str, dict[str, object]]:
    """Produce separately directional, indeterminate, and lower-level union views.

    This consumes generated network results. It does not admit classifications,
    change event or chronology eligibility, or authorize scientific publication.
    """
    if selection is None:
        selection = PropagationSelection()
    scenarios = [
        row
        for row in network.scenario_results
        if row.scenario.scenario_id == selection.scenario_id
    ]
    if len(scenarios) != 1:
        raise ValueError("projection requires one matching scenario")
    result = scenarios[0]
    events = _validate_scenario_ledger(network, result)
    selected = [
        row
        for row in result.evaluated_pairs
        if selection.matches(events[row.source_event_id], events[row.target_event_id])
    ]
    directed = sorted(
        (
            row
            for row in selected
            if row.candidate_status in {"definite_candidate", "possible_candidate"}
        ),
        key=lambda row: row.edge_id,
    )
    indeterminate = sorted(
        (row for row in selected if row.candidate_status == "indeterminate_order"),
        key=lambda row: row.edge_id,
    )
    metadata = {
        "build_id": network.events[0].build_id if network.events else None,
        "event_manifest_digest": network.event_manifest_digest,
        "selection": selection.as_dict(),
        "source_evaluated_pair_count": len(result.evaluated_pairs),
        "source_refused_pair_count": len(result.refusals),
        "source_refusals": [row.as_dict() for row in result.refusals],
        "excluded_non_pollen_event_count": len(network.excluded_non_pollen_events),
        "selected_evaluated_pair_count": len(selected),
        "scientific_publication_authorized": False,
        "assumptions": "Projection only; original event admission, candidate statuses, exact distance, lag bounds and refusal ledger remain authoritative.",
    }
    return {
        "directed_candidates.geojson": {
            **metadata,
            **candidate_geojson(
                directed, events, directional=True, scenario=result.scenario
            ),
        },
        "indeterminate_pairs.geojson": {
            **metadata,
            **candidate_geojson(
                indeterminate, events, directional=False, scenario=result.scenario
            ),
        },
        "lower_level_edge_union.json": {
            **metadata,
            **lower_level_union(directed, events),
        },
    }
