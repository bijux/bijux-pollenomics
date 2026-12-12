"""Joint synthetic scenarios retain one shared age at intermediate events."""

from __future__ import annotations

from dataclasses import replace

import pytest

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidatePropagationScenario,
)
from bijux_pollenomics.analysis.propagation.event_estimation import (
    estimate_first_observed,
)
from bijux_pollenomics.analysis.propagation.network import PhenomenonEvent
from bijux_pollenomics_dev.lra_validation.joint_propagation import evaluate_joint_path
from bijux_pollenomics_dev.lra_validation.propagation_challenge import _EVENTS, _inputs


def _event(spec: tuple[str, str, str, float, float, float, str]) -> PhenomenonEvent:
    template, samples = _inputs(spec)
    event = estimate_first_observed(samples, event_template=template).event
    assert event is not None
    return event


def test_joint_age_counterexample_and_completeness() -> None:
    path = [
        _event(("a", "a", "NO", 0, 1250, 1250, "a")),
        _event(("b", "b", "SE", 25, 1100, 1150, "b")),
        _event(("c", "c", "FI", 50, 1000, 1000, "c")),
    ]
    a, b, c = (event.event_id for event in path)
    assignments = [{a: 1250, b: 1100, c: 1000}, {a: 1250, b: 1150, c: 1000}]
    scenario = CandidatePropagationScenario("synthetic", 100, 100)
    result = evaluate_joint_path(path, assignments, scenario=scenario, complete=True)
    assert result["union_has_path"] is True
    assert (
        result["scenario_id"],
        result["maximum_distance_km"],
        result["maximum_lag_years"],
    ) == ("synthetic", 100, 100)
    assert result["status"] == "impossible"
    assert result["scenarios"][0]["ages_bp"] == assignments[0]
    altered = [path[0], replace(path[1], longitude=0.1), path[2]]
    altered_result = evaluate_joint_path(
        altered, assignments, scenario=scenario, complete=True
    )
    assert altered_result["event_ids"] == result["event_ids"]
    assert altered_result["event_manifest_digest"] != result["event_manifest_digest"]
    altered = [path[0], replace(path[1], older_bp=1160), path[2]]
    changed_interval = evaluate_joint_path(
        altered, assignments, scenario=scenario, complete=True
    )
    assert changed_interval["event_manifest_digest"] != result["event_manifest_digest"]
    assert [row["pair_statuses"] for row in result["scenarios"]] == [
        ["excluded_temporal_too_large", "definite_candidate"],
        ["definite_candidate", "excluded_temporal_too_large"],
    ]
    assert (
        evaluate_joint_path(path, assignments, scenario=scenario, complete=False)[
            "status"
        ]
        == "unresolved"
    )
    with pytest.raises(ValueError, match="outside"):
        evaluate_joint_path(
            path, [{a: 1250, b: 1099, c: 1000}], scenario=scenario, complete=True
        )


def test_retained_events_boundary_and_pair_refusal() -> None:
    path = [_event(_EVENTS[0]), _event(_EVENTS[5]), _event(_EVENTS[1])]
    assignment = {event.event_id: float(event.younger_bp or 0) for event in path}
    scenario = CandidatePropagationScenario("synthetic", 100, 100)
    result = evaluate_joint_path(path, [assignment], scenario=scenario, complete=True)
    assert result["status"] == "robust"
    assert result["union_has_path"] is True
    alias = _event(_EVENTS[6])
    refusal_path = [path[0], alias]
    refused = evaluate_joint_path(
        refusal_path,
        [{e.event_id: float(e.younger_bp or 0) for e in refusal_path}],
        scenario=scenario,
        complete=True,
    )
    assert refused["status"] == "refused"
    assert refused["scenarios"][0]["pair_statuses"] == ["refused:same_governed_site"]


def test_possible_and_closed_thresholds() -> None:
    path = [
        _event(("x", "x", "NO", 0, 1200, 1200, "x")),
        _event(("y", "y", "SE", 25, 1099, 1100, "y")),
    ]
    x, y = (event.event_id for event in path)
    scenario = CandidatePropagationScenario("synthetic", 100, 100)
    result = evaluate_joint_path(
        path, [{x: 1200, y: 1100}, {x: 1200, y: 1099}], scenario=scenario, complete=True
    )
    assert result["status"] == "possible"
    assert [row["path_feasible"] for row in result["scenarios"]] == [True, False]
    assert (
        evaluate_joint_path(
            path, [{x: 1200, y: 1100}], scenario=scenario, complete=False
        )["status"]
        == "unresolved"
    )
    with pytest.raises(ValueError, match="exactly"):
        evaluate_joint_path(path, [{x: 1200}], scenario=scenario, complete=True)
    with pytest.raises(ValueError, match="nonempty"):
        evaluate_joint_path(path, [], scenario=scenario, complete=True)
    assert (
        evaluate_joint_path(path, [], scenario=scenario, complete=False)["status"]
        == "unresolved"
    )
    with pytest.raises(ValueError, match="distinct"):
        evaluate_joint_path(
            [path[0], path[0]], [{x: 1200}], scenario=scenario, complete=True
        )


def test_joint_path_refuses_mixed_builds_before_assignments() -> None:
    from bijux_pollenomics.analysis.propagation.network import EventValidationError

    first = _event(("first", "first", "NO", 0, 1200, 1200, "first"))
    second = _event(("second", "second", "SE", 25, 1100, 1100, "second"))
    scenario = CandidatePropagationScenario("synthetic", 100, 100)
    assignments = [{first.event_id: 1200, second.event_id: 1100}]
    assert (
        evaluate_joint_path(
            [first, second], assignments, scenario=scenario, complete=True
        )["status"]
        == "robust"
    )
    mixed = [first, replace(second, build_id="other-build")]
    for rows, complete in ((assignments, True), ([], False), ([], True)):
        with pytest.raises(EventValidationError, match="one build_id") as error:
            evaluate_joint_path(mixed, rows, scenario=scenario, complete=complete)
        assert error.value.reason_code == "invalid_event_schema"


def test_joint_path_rejects_conflicting_ages_for_reused_observation() -> None:
    first = _event(("first", "first", "NO", 0, 5500, 5600, "first"))
    middle = _event(("middle", "middle", "SE", 25, 5550, 5550, "middle"))
    last = _event(("last", "last", "FI", 50, 5500, 5600, "last"))
    alias = replace(
        last,
        source_family=first.source_family,
        source_snapshot_id=first.source_snapshot_id,
        source_record_id=first.source_record_id,
        observation_ids=first.observation_ids,
        chronology_claim_id=first.chronology_claim_id,
    )
    ages = {first.event_id: 5600, middle.event_id: 5550, last.event_id: 5500}
    scenario = CandidatePropagationScenario("synthetic", 100, 100)
    assert (
        evaluate_joint_path(
            [first, middle, last], [ages], scenario=scenario, complete=True
        )["status"]
        == "robust"
    )
    with pytest.raises(ValueError, match="conflicting assigned ages"):
        evaluate_joint_path(
            [first, middle, alias], [ages], scenario=scenario, complete=True
        )
    alternate_record = replace(alias, source_record_id="another-record")
    with pytest.raises(ValueError, match="conflicting assigned ages"):
        evaluate_joint_path(
            [first, middle, alternate_record], [ages], scenario=scenario, complete=True
        )
    overlapping = replace(alias, observation_ids=(*first.observation_ids, "extra"))
    with pytest.raises(ValueError, match="conflicting assigned ages"):
        evaluate_joint_path(
            [first, middle, overlapping], [ages], scenario=scenario, complete=True
        )
    with pytest.raises(ValueError, match="conflicting assigned ages"):
        evaluate_joint_path(
            [first, alias],
            [{first.event_id: 5600, alias.event_id: 5500}],
            scenario=scenario,
            complete=True,
        )
    same_age = {first.event_id: 5550, alias.event_id: 5550}
    assert (
        evaluate_joint_path(
            [first, alias], [same_age], scenario=scenario, complete=True
        )["scenarios"][0]["ages_bp"]
        == same_age
    )
