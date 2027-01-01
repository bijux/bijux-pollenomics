"""Sharp switching extrema and a counterexample to unqualified ordering."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval
from bijux_pollenomics.analysis.ecology.disturbance_budget import (
    forest_bounds,
    nonautonomous_final,
)


def test_early_and_late_extrema_are_attained() -> None:
    assert forest_bounds(F(1, 2), 2, 1) == Interval(F(3, 8), F(5, 8))
    assert forest_bounds(F(1, 2), 2, 0) == Interval(F(7, 8), F(7, 8))
    assert forest_bounds(F(1, 2), 2, 2) == Interval(F(1, 8), F(1, 8))
    with pytest.raises(ValueError):
        forest_bounds(F(1, 2), 1, 2)


def test_time_dependent_nonmonotone_flow_defeats_endpoint_ordering() -> None:
    low, high = F(-1, 10), F(4, 10)
    early = (
        (F(1, 4), low, True),
        (F(1, 4), high, True),
        (F(1, 4), high, False),
        (F(1, 4), low, False),
    )
    middle = ((F(1, 4), low, False), (F(1, 2), high, True), (F(1, 4), low, False))
    late = (
        (F(1, 4), low, False),
        (F(1, 4), high, False),
        (F(1, 4), high, True),
        (F(1, 4), low, True),
    )
    assert nonautonomous_final(F(1, 2), early) == F(23, 40)
    assert nonautonomous_final(F(1, 2), late) == F(23, 40)
    assert nonautonomous_final(F(1, 2), middle) == F(9, 20)
