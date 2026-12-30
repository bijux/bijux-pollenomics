"""The geodesic search preserves every eligible source-owned pair."""

from __future__ import annotations

import itertools
import math

import pytest

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidatePropagationScenario,
)
from bijux_pollenomics.analysis.propagation.network import (
    evaluate_propagation_pair,
    generate_propagation_network,
    generate_propagation_network_exhaustive,
)
from bijux_pollenomics.core.geospatial.distance import wgs84_inverse_geodesic

from .support import event


def _scenario(radius: float) -> CandidatePropagationScenario:
    return CandidatePropagationScenario(
        scenario_id="geodesic-test", maximum_distance_km=radius, maximum_lag_years=500
    )


def _reference(events, radius):
    result = set()
    for source, target in itertools.permutations(events, 2):
        if source.site_id == target.site_id or set(source.observation_ids) & set(
            target.observation_ids
        ):
            continue
        distance = wgs84_inverse_geodesic(
            latitude_a=source.latitude,
            longitude_a=source.longitude,
            latitude_b=target.latitude,
            longitude_b=target.longitude,
        ).distance_km_unrounded
        if distance <= radius:
            result.add((source.event_id, target.event_id))
    return result


@pytest.mark.parametrize("radius", [0.0, 5e-324, 0.001, 100.0, 1500.0, 21000.0])
def test_both_searches_match_independent_geodesic_pairs(radius: float) -> None:
    points = [
        (69.5, 0),
        (69.5, 39),
        (60, -180),
        (60, 180),
        (90, -40),
        (90, 120),
        (-90, 60),
        (-90, -120),
        (0, 0),
        (0, math.nextafter(0.0, 1.0)),
    ]
    events = tuple(
        event(str(index), latitude=lat, longitude=lon, younger_bp=100, older_bp=100)
        for index, (lat, lon) in enumerate(points)
    )
    expected = _reference(events, radius)
    for generate in (
        generate_propagation_network,
        generate_propagation_network_exhaustive,
    ):
        result = generate(
            events, scenarios=(_scenario(radius),), geodesic_coverage=True
        )
        observed = {
            (row.source_event_id, row.target_event_id)
            for row in result.scenario_results[0].evaluated_pairs
        }
        assert observed == expected


def test_canonical_coincidence_and_v1_reported_identity_are_distinct() -> None:
    a = event("a", latitude=60, longitude=-180, younger_bp=200, older_bp=200)
    b = event("b", latitude=60, longitude=180, younger_bp=100, older_bp=100)
    v1 = evaluate_propagation_pair(a, b, scenario=_scenario(0), geodesic_coverage=False)
    v2 = evaluate_propagation_pair(a, b, scenario=_scenario(0), geodesic_coverage=True)
    assert v1.shared_location is False and v2.shared_location is True
    assert "reported_coordinates_equal" not in v1.as_dict()
    assert v2.reported_coordinates_equal is False
    assert v1.schema_version == "1.0.0" and v2.schema_version == "2.0.0"


def test_legacy_generator_stays_explicitly_unchanged() -> None:
    a = event("a", latitude=69.5, longitude=0)
    b = event("b", latitude=69.5, longitude=39)
    result = generate_propagation_network(
        (a, b), scenarios=(_scenario(1500),), geodesic_coverage=False
    )
    assert result.scenario_results[0].evaluated_pairs == ()


def test_inclusive_geodesic_boundary_and_just_below() -> None:
    a = event("a", latitude=69.5, longitude=0, younger_bp=200, older_bp=200)
    b = event("b", latitude=69.5, longitude=39, younger_bp=100, older_bp=100)
    cutoff = wgs84_inverse_geodesic(
        latitude_a=69.5, longitude_a=0, latitude_b=69.5, longitude_b=39
    ).distance_km_unrounded
    for radius, count in ((math.nextafter(cutoff, 0), 0), (cutoff, 2)):
        result = generate_propagation_network(
            (a, b), scenarios=(_scenario(radius),), geodesic_coverage=True
        )
        assert len(result.scenario_results[0].evaluated_pairs) == count


def test_shared_source_owner_is_refused_at_a_common_point() -> None:
    a = event("a", site_id="same", latitude=60, longitude=-180)
    b = event("b", site_id="same", latitude=60, longitude=180)
    result = generate_propagation_network(
        (a, b), scenarios=(_scenario(0),), geodesic_coverage=True
    ).scenario_results[0]
    assert not result.evaluated_pairs
    assert {row.reason_code for row in result.refusals} == {"same_governed_site"}
    assert all(row.propagation_contract_version == "2.0.0" for row in result.refusals)


def test_v2_direct_assessment_keeps_reported_and_geodesic_flags() -> None:
    from bijux_pollenomics.analysis.propagation.candidates import (
        assess_candidate_propagation,
    )

    result = assess_candidate_propagation(
        source_site_id="a",
        target_site_id="b",
        source_latitude=90,
        source_longitude=20,
        target_latitude=90,
        target_longitude=-60,
        source_younger_bp=200,
        source_older_bp=200,
        target_younger_bp=100,
        target_older_bp=100,
        geodesic_coverage=True,
    )
    assert result.shared_location is True
    assert result.reported_coordinates_equal is False


def test_index_matches_unfiltered_geodesics_over_global_points() -> None:
    import random

    randomizer = random.Random(1198)
    for case in range(20):
        events = tuple(
            event(
                f"{case}-{index}",
                latitude=randomizer.uniform(-90, 90),
                longitude=randomizer.uniform(-180, 180),
            )
            for index in range(12)
        )
        radius = randomizer.choice((0.00001, 100, 1500, 5000, 20000))
        result = generate_propagation_network(
            events, scenarios=(_scenario(radius),), geodesic_coverage=True
        ).scenario_results[0]
        assert {
            (r.source_event_id, r.target_event_id) for r in result.evaluated_pairs
        } == _reference(events, radius)


@pytest.mark.parametrize("bad", [None, 0, 1, "false"])
def test_profile_selection_requires_boolean(bad: object) -> None:
    with pytest.raises(ValueError, match="must be boolean"):
        generate_propagation_network((), geodesic_coverage=bad)


def test_current_default_uses_complete_versioned_geodesic_search() -> None:
    a = event("a", latitude=69.5, longitude=0, younger_bp=200, older_bp=200)
    b = event("b", latitude=69.5, longitude=39, younger_bp=100, older_bp=100)
    result = generate_propagation_network((a, b), scenarios=(_scenario(1500),))
    assert len(result.scenario_results[0].evaluated_pairs) == 2
    assert all(
        row.schema_version == "2.0.0"
        for row in result.scenario_results[0].evaluated_pairs
    )


@pytest.mark.parametrize(
    ("first", "second", "shared", "reported_equal"),
    [
        ((60.0, -180.0), (60.0, 180.0), True, False),
        ((90.0, 0.0), (90.0, 120.0), True, False),
        ((-90.0, 20.0), (-90.0, -30.0), True, False),
        ((60.0, 10.0), (60.0, 10.0), True, True),
        ((60.0, 10.0), (60.0, 10.1), False, False),
    ],
)
def test_current_shared_location_is_canonical(
    first: tuple[float, float],
    second: tuple[float, float],
    shared: bool,
    reported_equal: bool,
) -> None:
    a = event("a", latitude=first[0], longitude=first[1])
    b = event("b", latitude=second[0], longitude=second[1])
    result = evaluate_propagation_pair(a, b)
    assert result.shared_location is shared
    assert result.reported_coordinates_equal is reported_equal
