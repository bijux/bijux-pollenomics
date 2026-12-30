"""Select and project maintained propagation results without readmitting evidence."""

from __future__ import annotations

from ....core.geospatial.distance import (
    reported_coordinates_coincident,
    wgs84_inverse_geodesic,
)
from ..network import (
    GeodesicPropagationCandidate,
    PhenomenonEvent,
    PropagationCandidate,
    PropagationNetworkResult,
    PropagationPairRefusal,
    PropagationScenarioResult,
)
from ..network.codec import _event_manifest_digest
from ..network.identity import _stable_id
from ..network.pairs import _build_refusal, _pair_refusal_reason
from ..network.reconciliation import _build_reconciliation
from .geojson import candidate_geojson
from .relation import _require_candidate_decision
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


def _validate_scenario_ledger(
    network: PropagationNetworkResult, result: PropagationScenarioResult
) -> dict[str, PhenomenonEvent]:
    events = {event.event_id: event for event in network.events}
    all_events = (*network.events, *network.excluded_non_pollen_events)
    if (
        len({event.event_id for event in all_events}) != len(all_events)
        or any(event.evidence_domain != "pollen_context" for event in network.events)
        or any(
            event.evidence_domain == "pollen_context"
            for event in network.excluded_non_pollen_events
        )
    ):
        raise ValueError("projection requires a unique governed pollen event roster")
    if _event_manifest_digest(network.events) != network.event_manifest_digest:
        raise ValueError("projection event manifest does not match its input events")
    if len({row.edge_id for row in result.evaluated_pairs}) != len(
        result.evaluated_pairs
    ):
        raise ValueError("projection candidate edge identities must be unique")
    if len({row.pair_id for row in result.refusals}) != len(result.refusals):
        raise ValueError("projection refusal identities must be unique")

    decisions: tuple[PropagationCandidate | PropagationPairRefusal, ...] = (
        *result.evaluated_pairs,
        *result.refusals,
    )
    if len({(row.source_event_id, row.target_event_id) for row in decisions}) != len(
        decisions
    ):
        raise ValueError("projection requires one decision per directed event pair")
    for row in result.evaluated_pairs:
        source, target = (
            events.get(row.source_event_id),
            events.get(row.target_event_id),
        )
        if source is None or target is None:
            raise ValueError("projection candidate references an unavailable event")
        if (
            row.event_manifest_digest != network.event_manifest_digest
            or row.cross_border is not (source.country_code != target.country_code)
        ):
            raise ValueError(
                "projection candidate conflicts with governed endpoint identity"
            )
        if (
            row.directional_arrow_allowed
            is not (
                row.candidate_status in {"definite_candidate", "possible_candidate"}
            )
            or row.route_interpretation_allowed is not False
            or row.map_geometry_role != "endpoint_connection_only"
        ):
            raise ValueError("projection candidate has invalid arrow or route posture")
        _require_candidate_decision(row, source, target, result.scenario)
        if row.edge_id != _stable_id(
            "edge",
            result.scenario.scenario_id,
            source.threshold_profile_id,
            source.resolution,
            source.feature_key,
            source.event_id,
            target.event_id,
            row.propagation_contract_version,
        ):
            raise ValueError(
                "projection candidate edge identity does not match its pair"
            )
        if (
            source.latitude is None
            or source.longitude is None
            or target.latitude is None
            or target.longitude is None
        ):
            raise ValueError("projection candidate lacks governed coordinates")
        coordinates = {
            "latitude_a": source.latitude,
            "longitude_a": source.longitude,
            "latitude_b": target.latitude,
            "longitude_b": target.longitude,
        }
        distance = wgs84_inverse_geodesic(**coordinates)
        reported_equal = (source.latitude, source.longitude) == (
            target.latitude,
            target.longitude,
        )
        shared_location = reported_equal and distance.distance_km_unrounded == 0
        if isinstance(row, GeodesicPropagationCandidate):
            shared_location = reported_coordinates_coincident(**coordinates)
            if row.reported_coordinates_equal is not reported_equal:
                raise ValueError(
                    "projection candidate conflicts with coordinate equality"
                )
        if (
            row.distance_km_unrounded != distance.distance_km_unrounded
            or row.distance_km_display != distance.distance_km_display
            or row.shared_location is not shared_location
        ):
            raise ValueError(
                "projection candidate distance conflicts with governed coordinates"
            )
    for refusal in result.refusals:
        source, target = (
            events.get(refusal.source_event_id),
            events.get(refusal.target_event_id),
        )
        if source is None or target is None or source.event_id == target.event_id:
            raise ValueError("projection refusal references an unavailable event pair")
        reason = _pair_refusal_reason(source, target)
        if reason is None or refusal != _build_refusal(
            source,
            target,
            result.scenario,
            reason,
            propagation_contract_version=refusal.propagation_contract_version,
        ):
            raise ValueError("projection refusal conflicts with governed pair decision")
    expected = _build_reconciliation(
        all_events, network.events, result.evaluated_pairs, result.refusals
    )
    if result.reconciliation != expected:
        raise ValueError(
            "projection scenario ledger does not reconcile with its decisions"
        )

    return events
