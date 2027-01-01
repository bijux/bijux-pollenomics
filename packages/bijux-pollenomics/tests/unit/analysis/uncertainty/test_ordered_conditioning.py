from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.ordered_conditioning import (
    AgePair,
    condition_order,
)


def test_joint_conditioning_differs_from_independent_marginal_recombination():
    law = tuple(AgePair(u, v, Q(1, 4), u == v) for u in (0, 1) for v in (0, 1))
    assert condition_order(law) == (Q(3, 4), Q(2, 3), Q(1, 3), Q(2, 3))
    assert Q(1, 3) * (1 - Q(2, 3)) == Q(1, 9)
    assert (1 - Q(1, 3)) * (1 - Q(2, 3)) + Q(1, 3) * Q(2, 3) == Q(4, 9)


def test_zero_mass_and_unnormalized_laws_refused():
    with pytest.raises(ValueError):
        condition_order((AgePair(1, 0, Q(1), False),))
    with pytest.raises(ValueError):
        condition_order((AgePair(0, 0, Q(1, 2), True),))
