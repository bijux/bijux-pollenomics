"""Every candidate path enforces the same event-build boundary."""

from dataclasses import replace

import pytest

from bijux_pollenomics.analysis.propagation.candidates import (
    assess_candidate_propagation,
)
from bijux_pollenomics.analysis.propagation.network import (
    EventValidationError,
    PropagationCandidate,
    evaluate_propagation_pair,
    generate_propagation_network,
    generate_propagation_network_exhaustive,
)

from .support import event


def test_pair_and_both_network_paths_refuse_mixed_builds() -> None:
    first = event("first", younger_bp=1200, older_bp=1200)
    second = event("second", younger_bp=1100, older_bp=1100)
    assert isinstance(evaluate_propagation_pair(first, second), PropagationCandidate)
    assert generate_propagation_network((first, second)).scenario_results
    second = replace(second, build_id="other-build")
    for left, right in ((first, second), (second, first)):
        with pytest.raises(EventValidationError, match="one build_id") as error:
            evaluate_propagation_pair(left, right)
        assert error.value.reason_code == "invalid_event_schema"
        for generate in (
            generate_propagation_network,
            generate_propagation_network_exhaustive,
        ):
            with pytest.raises(EventValidationError, match="one build_id") as error:
                generate((left, right))
            assert error.value.reason_code == "invalid_event_schema"


@pytest.mark.parametrize(
    ("first", "second", "shared"),
    [
        ((0.0, 180.0), (0.0, -180.0), False),
        ((90.0, 0.0), (90.0, 120.0), False),
        ((-90.0, 20.0), (-90.0, -30.0), False),
        ((0.0, 180.0), (0.0, 180.0), True),
    ],
)
def test_zero_distance_does_not_replace_exact_reported_coordinate_identity(
    first: tuple[float, float], second: tuple[float, float], shared: bool
) -> None:
    a = event(
        "a", latitude=first[0], longitude=first[1], younger_bp=1200, older_bp=1200
    )
    b = event(
        "b", latitude=second[0], longitude=second[1], younger_bp=1100, older_bp=1100
    )
    result = evaluate_propagation_pair(a, b, geodesic_coverage=False)
    assert isinstance(result, PropagationCandidate)
    assert result.distance_km_unrounded == 0.0
    assert result.shared_location is shared
    assert result.as_dict()["shared_location"] is shared
    direct = assess_candidate_propagation(
        source_site_id=a.site_id,
        target_site_id=b.site_id,
        source_latitude=first[0],
        source_longitude=first[1],
        target_latitude=second[0],
        target_longitude=second[1],
        source_younger_bp=1200,
        source_older_bp=1200,
        target_younger_bp=1100,
        target_older_bp=1100,
        geodesic_coverage=False,
    )
    assert direct.shared_location is shared


def test_conflicting_builds_refuse_before_duplicate_event_reconciliation() -> None:
    original = event("duplicate")
    different_build = replace(original, build_id="other-build")
    for generate in (
        generate_propagation_network,
        generate_propagation_network_exhaustive,
    ):
        with pytest.raises(EventValidationError, match="one build_id"):
            generate((original, different_build))


def test_candidate_schema_records_exact_coordinate_flag_semantics() -> None:
    import json

    from tests.support.repository import SCIENTIFIC_CONTRACTS_ROOT

    schema = json.loads(
        (SCIENTIFIC_CONTRACTS_ROOT / "propagation-candidate.schema.json").read_text()
    )
    description = schema["properties"]["shared_location"]["description"]
    assert "exactly equal validated numeric latitude and longitude" in description
    assert "not physical coincidence" in description
    assert "antimeridian or polar" in description
