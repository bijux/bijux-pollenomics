from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.chronology_resolution import (
    equal_cost_testing_error,
    pseudo_true_posterior,
)


def test_shared_pair_discrimination_and_indistinguishability() -> None:
    assert equal_cost_testing_error(F(1, 4), F(3, 4)) == F(1, 4)
    assert equal_cost_testing_error(F(1, 2), F(1, 2)) == F(1, 2)
    assert equal_cost_testing_error(F(0), F(1)) == 0
    with pytest.raises(ValueError):
        equal_cost_testing_error(F(-1, 4), F(1, 2))
    with pytest.raises(ValueError):
        equal_cost_testing_error(0.5, F(1, 2))  # type: ignore[arg-type]


def test_wrong_chronology_concentrates_along_typical_exact_sequence() -> None:
    assert pseudo_true_posterior(0) == F(1, 2)
    assert pseudo_true_posterior(1) == F(16, 19)
    assert pseudo_true_posterior(2) == F(256, 265)
    assert pseudo_true_posterior(8) > F(999, 1000)
    for invalid in (-1, True, 1.5):
        with pytest.raises(ValueError):
            pseudo_true_posterior(invalid)  # type: ignore[arg-type]
