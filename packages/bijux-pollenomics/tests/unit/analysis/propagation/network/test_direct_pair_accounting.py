"""Compare batch propagation with direct decisions on declared populations."""

from collections.abc import Callable
from dataclasses import replace
from itertools import permutations, product

import pytest

from bijux_pollenomics.analysis.propagation.network import (
    EventValidationError,
    PhenomenonEvent,
    PropagationNetworkResult,
    PropagationPairRefusal,
    evaluate_propagation_pair,
    generate_propagation_network,
    generate_propagation_network_exhaustive,
)

from .support import event


def _ordered_decisions(
    result: PropagationNetworkResult,
) -> dict[tuple[str, str], str]:
    scenario = result.scenario_results[0]
    return {
        (row.source_event_id, row.target_event_id): (
            row.reason_code
            if isinstance(row, PropagationPairRefusal)
            else row.candidate_status
        )
        for row in (*scenario.evaluated_pairs, *scenario.refusals)
    }


def _direct_decisions(
    events: tuple[PhenomenonEvent, ...],
) -> dict[tuple[str, str], str]:
    decisions = {}
    for source, target in permutations(events, 2):
        row = evaluate_propagation_pair(source, target)
        decisions[source.event_id, target.event_id] = (
            row.reason_code
            if isinstance(row, PropagationPairRefusal)
            else row.candidate_status
        )
    return decisions


@pytest.mark.parametrize("metadata", tuple(product((False, True), repeat=4)))
def test_whole_pollen_taxon_metadata_is_incidental(metadata: tuple[bool, ...]) -> None:
    def whole(name: str, age: int, concept: bool, qualifier: bool) -> PhenomenonEvent:
        return replace(
            event(
                name,
                resolution="whole_pollen",
                feature_key="whole:pollen",
                younger_bp=age,
                older_bp=age,
            ),
            accepted_taxon_concept_id=f"concept-{name}" if concept else None,
            taxonomic_qualifier="accepted" if qualifier else None,
            event_id="",
        )

    source = whole("first", 150, *metadata[:2])
    target = whole("second", 100, *metadata[2:])
    expected = _direct_decisions((source, target))
    assert expected[source.event_id, target.event_id] == "definite_candidate"
    for generate in (
        generate_propagation_network,
        generate_propagation_network_exhaustive,
    ):
        assert _ordered_decisions(generate((target, source))) == expected


def test_batch_refusals_use_direct_precedence_in_both_orientations() -> None:
    population = (
        event("valid", younger_bp=150, older_bp=150),
        event("valid-target", younger_bp=100, older_bp=100),
        event("method", method_compatibility_key="incompatible_method"),
        event("measurement", measurement_semantics_id="incompatible_measurement"),
        event("threshold", threshold_profile_id="different_threshold"),
        event(
            "both-invalid", latitude=None, longitude=None, preaggregation_valid=False
        ),
        event("missing-point", latitude=None, longitude=None),
    )
    expected = _direct_decisions(population)
    assert len(expected) == 42
    assert (
        expected[population[-2].event_id, population[-1].event_id]
        == "invalid_preaggregation"
    )
    assert (
        expected[population[-1].event_id, population[-2].event_id]
        == "invalid_preaggregation"
    )
    assert {
        "incompatible_evidence_method",
        "incompatible_measurement_semantics",
    } <= set(expected.values())
    for generate in (
        generate_propagation_network,
        generate_propagation_network_exhaustive,
    ):
        assert _ordered_decisions(generate(population)) == expected
        assert _ordered_decisions(generate(population[::-1])) == expected


def test_country_partitions_require_near_border_context() -> None:
    first = event("swe-near", country_code="SE", latitude=59.908, longitude=11.89)
    second = event(
        "nor-near",
        country_code="NO",
        latitude=59.917,
        longitude=11.85,
        younger_bp=5550,
        older_bp=5550,
    )
    third = event(
        "swe-control",
        country_code="SE",
        latitude=59.906,
        longitude=11.90,
        younger_bp=5575,
        older_bp=5575,
    )
    with pytest.raises(EventValidationError):
        event("unresolved-country", country_code="UNASSIGNED")
    population = (first, second, third)
    expected = _direct_decisions(population)

    def partitioned(
        generate: Callable[[tuple[PhenomenonEvent, ...]], PropagationNetworkResult],
        buffer_degrees: float,
    ) -> dict[tuple[str, str], str]:
        combined = {}
        for country in ("SE", "NO"):
            owned = {row.event_id for row in population if row.country_code == country}
            frame = tuple(
                row
                for row in population
                if row.event_id in owned
                or (
                    row.longitude is not None
                    and abs(row.longitude - 11.87) <= buffer_degrees
                )
            )
            combined.update(
                {
                    pair: value
                    for pair, value in _ordered_decisions(generate(frame)).items()
                    if pair[0] in owned
                }
            )
        return combined

    for generate in (
        generate_propagation_network,
        generate_propagation_network_exhaustive,
    ):
        assert _ordered_decisions(generate(population)) == expected

        # The synthetic boundary has sufficient context at 0.05 degrees.
        assert partitioned(generate, 0.05) == expected
        unbuffered = partitioned(generate, 0.005)
        assert set(expected) - set(unbuffered) == {
            pair for pair in expected if second.event_id in pair
        }
