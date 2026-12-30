"""Scenario thresholds remain part of each pair's configuration identity."""

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidatePropagationScenario,
)
from bijux_pollenomics.analysis.propagation.network import evaluate_propagation_pair

from ..support import event


def test_lag_cutoff_changes_decision_and_configuration_identity() -> None:
    source = event("source", site_id="source", younger_bp=5600, older_bp=5600)
    target = event("target", site_id="target", younger_bp=5500, older_bp=5500)
    broad = CandidatePropagationScenario("same-id", 100.0, 100.0)
    narrow = CandidatePropagationScenario("same-id", 100.0, 99.0)
    accepted = evaluate_propagation_pair(source, target, scenario=broad)
    refused = evaluate_propagation_pair(source, target, scenario=narrow)
    assert accepted.candidate_status == "definite_candidate"
    assert refused.candidate_status == "excluded_temporal_too_large"
    assert accepted.edge_id == refused.edge_id
    assert accepted.config_digest != refused.config_digest


def test_refusal_identity_also_binds_thresholds() -> None:
    source = event("source", site_id="same")
    target = event("target", site_id="same")
    first = evaluate_propagation_pair(
        source, target, scenario=CandidatePropagationScenario("same-id", 100, 100)
    )
    second = evaluate_propagation_pair(
        source, target, scenario=CandidatePropagationScenario("same-id", 100, 99)
    )
    assert first.reason_code == second.reason_code == "same_governed_site"
    assert first.config_digest != second.config_digest


def test_equivalent_threshold_numbers_and_legacy_profile() -> None:
    source = event("source", younger_bp=5600, older_bp=5600)
    target = event("target", younger_bp=5500, older_bp=5500)
    integers = CandidatePropagationScenario("same-id", 100, 100)
    floats = CandidatePropagationScenario("same-id", 100.0, 100.0)
    assert evaluate_propagation_pair(
        source, target, scenario=integers
    ).config_digest == (
        evaluate_propagation_pair(source, target, scenario=floats).config_digest
    )
    from bijux_pollenomics.analysis.propagation.network.identity import _stable_digest

    legacy = evaluate_propagation_pair(
        source, target, scenario=integers, geodesic_coverage=False
    )
    assert legacy.config_digest == _stable_digest(
        "same-id", source.config_digest, target.config_digest
    )


def test_explanation_refuses_redefined_scenario_even_if_decision_is_unchanged() -> None:
    from dataclasses import replace

    import pytest

    from bijux_pollenomics.analysis.propagation.projection.relation import (
        candidate_relation_details,
    )

    source = event("source", younger_bp=5600, older_bp=5600)
    target = event("target", younger_bp=5500, older_bp=5500)
    scenario = CandidatePropagationScenario("same-id", 100, 100)
    row = evaluate_propagation_pair(source, target, scenario=scenario)
    assert candidate_relation_details(row, source, target, scenario)
    with pytest.raises(ValueError, match="scenario identity"):
        candidate_relation_details(
            row, source, target, replace(scenario, maximum_lag_years=101)
        )


def test_distinct_representable_large_integer_thresholds_do_not_alias() -> None:
    source = event("source", younger_bp=5600, older_bp=5600)
    target = event("target", younger_bp=5500, older_bp=5500)
    first = CandidatePropagationScenario("large", 2**53, 100)
    second = CandidatePropagationScenario("large", 2**53 + 1, 100)
    assert evaluate_propagation_pair(source, target, scenario=first).config_digest != (
        evaluate_propagation_pair(source, target, scenario=second).config_digest
    )
