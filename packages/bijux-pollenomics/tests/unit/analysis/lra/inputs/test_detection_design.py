"""Exact finite count-allocation controls with synthetic classification models."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inputs.detection_design import (
    CountingDesign,
    DetectionModel,
    evaluate_detection_design,
    optimal_detection_designs,
)


def test_no_counts_calibration_ambiguity_and_finite_budget() -> None:
    model = DetectionModel(F(0), F(1), F(1, 2), F(1), F(1))
    none = CountingDesign("no-counts", F(1), F(1), F(1), 0)
    perfect = CountingDesign("perfect", F(1), F(1), F(2), 1)
    ambiguous = CountingDesign("ambiguous", F(1, 2), F(1, 2), F(1), 4)
    assert evaluate_detection_design(model, none).expected_loss == F(1, 2)
    assert evaluate_detection_design(model, perfect).expected_loss == 0
    assert evaluate_detection_design(model, ambiguous).expected_loss == F(1, 2)
    assert (
        optimal_detection_designs(model, (none, perfect, ambiguous), budget=F(1))[
            0
        ].source_id
        == "no-counts"
    )
    winners = optimal_detection_designs(model, (none, perfect, ambiguous), budget=F(2))
    assert [w.source_id for w in winners] == ["perfect"]


def test_sequential_design_uses_its_actual_stopped_outcomes() -> None:
    model = DetectionModel(F(0), F(1), F(1, 2), F(1), F(1))
    sequential = CountingDesign("sequential", F(9, 10), F(9, 10), F(1), 3, target=2)
    fixed = CountingDesign("fixed", F(9, 10), F(9, 10), F(1), 3)
    result = evaluate_detection_design(model, sequential)
    assert result.maximum_cost == 3
    assert result.expected_loss == F(7, 250)
    assert evaluate_detection_design(model, fixed).expected_loss <= result.expected_loss


def test_uncalibrated_or_unsupported_inputs_refuse() -> None:
    with pytest.raises(ValueError, match="calibrated"):
        CountingDesign("unknown", None, F(1), F(1), 2)
    with pytest.raises(ValueError, match="positive cap"):
        CountingDesign("no-counts", F(1), F(1), F(1), 0, target=1)
    with pytest.raises(ValueError, match="distinct"):
        DetectionModel(F(1, 2), F(1, 2), F(1, 2), F(1), F(1))


def test_imperfect_channel_risk_matches_independent_path_enumeration() -> None:
    from itertools import product

    model = DetectionModel(F(0), F(1), F(1, 2), F(1), F(1))
    cheap = CountingDesign("cheap-three", F(9, 10), F(9, 10), F(1), 3)
    expensive = CountingDesign("expensive-two", F(9, 10), F(9, 10), F(2), 2)
    result = evaluate_detection_design(model, cheap)
    # Independently aggregate each fixed-length observation path by its count.
    grouped: dict[int, list[F]] = {}
    for path in product((False, True), repeat=3):
        successes = sum(path)
        pair = grouped.setdefault(successes, [F(0), F(0)])
        pair[0] += F(1, 10) ** successes * F(9, 10) ** (3 - successes)
        pair[1] += F(9, 10) ** successes * F(1, 10) ** (3 - successes)
    independent = sum(
        (min(first / 2, second / 2) for first, second in grouped.values()), F(0)
    )
    assert result.expected_loss == independent == F(7, 250)
    assert [
        w.source_id
        for w in optimal_detection_designs(model, (cheap, expensive), budget=F(3))
    ] == ["cheap-three"]


def test_zero_target_count_is_a_conditional_outcome_not_ecological_absence() -> None:
    from bijux_pollenomics.analysis.lra.inputs.detection_design import (
        detection_outcomes,
    )

    model = DetectionModel(F(0), F(1), F(1, 2), F(1), F(1))
    design = CountingDesign("three", F(9, 10), F(9, 10), F(1), 3)
    zero = next(
        row for row in detection_outcomes(model, design) if row.target_count == 0
    )
    assert zero.other_count == 3
    assert (zero.first_probability, zero.second_probability) == (
        F(729, 1000),
        F(1, 1000),
    )
    assert zero.actions == ("first",)
    assert zero.weighted_loss == F(1, 2000)


def test_zero_prior_mass_outcome_is_not_presented_as_a_decision() -> None:
    from bijux_pollenomics.analysis.lra.inputs.detection_design import (
        detection_outcomes,
    )

    model = DetectionModel(F(0), F(1), F(0), F(1), F(1))
    perfect = CountingDesign("perfect", F(1), F(1), F(1), 1)
    positive = next(
        row for row in detection_outcomes(model, perfect) if row.target_count == 1
    )
    assert positive.actions == ()


def test_unknown_channel_uses_one_common_minimax_policy() -> None:
    from bijux_pollenomics.analysis.lra.inputs.detection_design import (
        minimax_calibration_policy,
    )

    model = DetectionModel(F(0), F(1), F(1, 2), F(1), F(1))
    calibrated = CountingDesign("calibrated", F(9, 10), F(9, 10), F(1), 1)
    ambiguous = CountingDesign("ambiguous", F(1, 2), F(1, 2), F(1), 1)
    assert evaluate_detection_design(model, calibrated).expected_loss == F(1, 10)
    policies = minimax_calibration_policy(model, (calibrated, ambiguous))
    assert policies and all(policy.worst_loss == F(1, 2) for policy in policies)
    assert all("ambiguous" in policy.worst_states for policy in policies)
    with pytest.raises(ValueError, match="share one stopping and cost"):
        minimax_calibration_policy(
            model, (calibrated, CountingDesign("different", F(1), F(1), F(1), 2))
        )
    with pytest.raises(ValueError, match="policy space"):
        minimax_calibration_policy(
            model, (CountingDesign("large", F(1), F(1), F(1), 12),)
        )


def test_joint_allocation_compares_distinct_site_counts_under_budget() -> None:
    from bijux_pollenomics.analysis.lra.inputs.detection_design import (
        SamplingAllocation,
        evaluate_sampling_allocation,
        optimal_sampling_allocations,
    )

    model = DetectionModel(F(0), F(1), F(1, 2), F(1), F(1))
    first = CountingDesign("site-a", F(9, 10), F(9, 10), F(1), 1)
    second = CountingDesign("site-b", F(9, 10), F(9, 10), F(1), 2)
    no_counts = SamplingAllocation("none", ())
    one_site = SamplingAllocation("one-site", (first,))
    both = SamplingAllocation("both-sites", (first, second))
    assert evaluate_sampling_allocation(model, no_counts).expected_loss == F(1, 2)
    assert evaluate_sampling_allocation(model, one_site).expected_loss == F(1, 10)
    assert evaluate_sampling_allocation(model, both).expected_loss == F(7, 250)
    assert [
        w.source_id
        for w in optimal_sampling_allocations(
            model, (no_counts, one_site, both), budget=F(2)
        )
    ] == ["one-site"]
    assert [
        w.source_id
        for w in optimal_sampling_allocations(
            model, (no_counts, one_site, both), budget=F(3)
        )
    ] == ["both-sites"]
    with pytest.raises(ValueError, match="site identities"):
        SamplingAllocation("duplicate", (first, first))
