from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.forest_response import (
    State,
    comparison_svg,
    contrast_bounds,
)


def test_pollen_increase_permits_falling_constant_or_rising_forest():
    pairs = (
        (State(Q(3, 4), Q(1, 6)), State(Q(1, 4), Q(6))),
        (State(Q(1, 2), Q(1, 2)), State(Q(1, 2), Q(2))),
        (State(Q(1, 3), Q(1)), State(Q(2, 3), Q(1))),
    )
    assert contrast_bounds(pairs, (Q(1, 3), Q(2, 3))) == (-Q(1, 2), Q(1, 3))
    assert contrast_bounds((pairs[-1],), (Q(1, 3), Q(2, 3))) == (Q(1, 3), Q(1, 3))
    assert "−1/2" in comparison_svg()


def test_boundaries_and_incompatible_joint_state():
    assert State(Q(0), Q(3)).pollen() == 0
    assert State(Q(1), Q(3)).pollen() == 1
    with pytest.raises(ValueError):
        State(Q(1, 2), Q(0)).pollen()
    with pytest.raises(ValueError):
        contrast_bounds(
            ((State(Q(1, 2), Q(1)), State(Q(1, 2), Q(1))),), (Q(1, 3), Q(2, 3))
        )
