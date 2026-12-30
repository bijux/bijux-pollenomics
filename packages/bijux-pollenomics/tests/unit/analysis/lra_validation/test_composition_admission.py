"""Source-independent numerical admission controls."""

from fractions import Fraction
import math

import pytest

from bijux_pollenomics.analysis.lra_validation.composition_admission import (
    admit_direct_composition,
    admit_weighted_counts,
)
from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal


def test_direct_composition_retains_rounding_residual_and_refuses_excess() -> None:
    assert admit_direct_composition({"a": 0.9, "b": 0.1}) != 0
    admit_direct_composition({"a": math.nextafter(0.0, 1.0), "b": 1.0})
    with pytest.raises(ValidationRefusal, match="signed residual"):
        admit_direct_composition({"a": 0.5000000004, "b": 0.5000000004})
    with pytest.raises(ValidationRefusal):
        admit_direct_composition({"a": float("nan"), "b": 1.0})


def test_weighted_counts_verify_operands_and_exact_reference() -> None:
    counts = {"one": {"a": 1, "b": 2}, "two": {"a": 2, "b": 1}}
    weights = {"one": 1.0, "two": 0.5}
    values = {
        "a": ((1 / 3) * 1.0 + (2 / 3) * 0.5) / 1.5,
        "b": ((2 / 3) * 1.0 + (1 / 3) * 0.5) / 1.5,
    }
    admitted = admit_weighted_counts(values, counts=counts, weights=weights)
    assert sum(dict(admitted.reference).values(), Fraction()) == 1
    assert abs(admitted.signed_mass_residual) <= admitted.absolute_component_error
    with pytest.raises(ValidationRefusal, match="construction"):
        admit_weighted_counts(
            values | {"a": values["a"] + 1e-9}, counts=counts, weights=weights
        )
    with pytest.raises(ValidationRefusal):
        admit_weighted_counts(values, counts=counts, weights=weights | {"two": -1.0})


def test_current_direct_scores_refuse_excess_even_for_identical_inputs() -> None:
    from bijux_pollenomics.analysis.lra_validation.current_composition_scoring import (
        hellinger_direct,
        score_direct_pollen,
        score_direct_vegetation,
    )

    excess = {"a": 0.5000000004, "b": 0.5000000004}
    with pytest.raises(ValidationRefusal):
        hellinger_direct(excess, excess)
    with pytest.raises(ValidationRefusal):
        score_direct_vegetation(excess, excess)
    with pytest.raises(ValidationRefusal):
        score_direct_pollen(excess, {"a": 1, "b": 1})
    with pytest.raises(ValidationRefusal):
        hellinger_direct({"a": 1.0, "b": 8e-10}, {"a": 0.0, "b": 1.0})
    assert hellinger_direct({"a": 1.0, "b": 0.0}, {"a": 0.0, "b": 1.0}).value == 1.0


def test_current_weighted_score_retains_exact_mass_evidence() -> None:
    from bijux_pollenomics.analysis.lra_validation.current_composition_scoring import (
        score_weighted_pollen,
    )

    counts = {"one": {"a": 1, "b": 2}, "two": {"a": 2, "b": 1}}
    weights = {"one": 1.0, "two": 0.5}
    values = {
        "a": ((1 / 3) * 1.0 + (2 / 3) * 0.5) / 1.5,
        "b": ((2 / 3) * 1.0 + (1 / 3) * 0.5) / 1.5,
    }
    result = score_weighted_pollen(
        values, {"a": 1, "b": 2}, counts=counts, weights=weights
    )
    assert result.score.status == "scored"
    assert (
        abs(result.prediction_mass_residual) <= result.prediction_component_error_bound
    )
