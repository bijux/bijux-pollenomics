from fractions import Fraction as Q
from itertools import product

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.regularity_selection import (
    fit,
    squared_error,
)


def test_smooth_and_step_controls() -> None:
    assert fit((Q(1, 2), Q(1, 2)), Q(1, 10)) == (Q(1, 2), Q(1, 2))
    step = (Q(1, 4), Q(3, 4))
    assert fit(step, Q(1, 10)) == step
    assert squared_error(step, step) == 0


def test_independent_and_correlated_noise_have_different_selection_frequencies() -> (
    None
):
    values = (Q(-1, 4), Q(1, 4))
    independent = [(Q(1, 2) + a, Q(1, 2) + b) for a, b in product(values, repeat=2)]
    correlated = [(Q(1, 2) + a, Q(1, 2) - a) for a in values]
    assert sum(fit(y, Q(1, 10))[0] != fit(y, Q(1, 10))[1] for y in independent) == 2
    assert all(fit(y, Q(1, 10))[0] != fit(y, Q(1, 10))[1] for y in correlated)


def test_operator_mismatch_and_outside_family() -> None:
    truth = (Q(1, 4), Q(3, 4))
    swapped = (truth[1], truth[0])
    assert squared_error(fit(swapped, Q(1, 10)), truth) == Q(1, 2)
    with pytest.raises(ValueError):
        squared_error((Q(0), Q(0)), (Q(-1), Q(0)))
    with pytest.raises(ValueError):
        fit((Q(0), Q(0), Q(0)), Q(1))  # type: ignore[arg-type]
