from fractions import Fraction

import pytest

from bijux_pollenomics_dev.source_completion.land_use.scenario_ancestry import (
    reported_pair_likelihood,
)


def test_duplicate_reports_count_one_shared_measurement() -> None:
    supported = Fraction(3, 4)
    alternative = Fraction(1, 4)
    shared = reported_pair_likelihood(probability=supported, independent=False)
    shared_alternative = reported_pair_likelihood(
        probability=alternative, independent=False
    )
    naive = reported_pair_likelihood(probability=supported, independent=True)
    naive_alternative = reported_pair_likelihood(
        probability=alternative, independent=True
    )
    assert (shared, shared_alternative, shared / shared_alternative) == (
        Fraction(3, 4),
        Fraction(1, 4),
        Fraction(3),
    )
    assert (naive, naive_alternative, naive / naive_alternative) == (
        Fraction(9, 16),
        Fraction(1, 16),
        Fraction(9),
    )


@pytest.mark.parametrize("probability", [Fraction(-1, 2), Fraction(3, 2), 0.5])
def test_invalid_probabilities_are_refused(probability: object) -> None:
    with pytest.raises(ValueError):
        reported_pair_likelihood(probability=probability, independent=False)  # type: ignore[arg-type]


def test_boundary_probabilities() -> None:
    for p in (Fraction(0), Fraction(1)):
        assert reported_pair_likelihood(probability=p, independent=True) == p
        assert reported_pair_likelihood(probability=p, independent=False) == p


@pytest.mark.parametrize("model", [0, 1, "false", None])
def test_non_boolean_dependence_model_is_refused(model: object) -> None:
    with pytest.raises(TypeError, match="independent must be a bool"):
        reported_pair_likelihood(probability=Fraction(1, 2), independent=model)  # type: ignore[arg-type]
