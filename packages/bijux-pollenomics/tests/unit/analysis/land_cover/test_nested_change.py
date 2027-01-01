from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.land_cover.nested_change import Cell, changes


def test_joint_allocations_preserve_total_open_change():
    represented = Cell(Q(3, 10), Q(3, 10), Q(4, 10), Q(2, 10))
    down = Cell(Q(1, 2), Q(1, 2), Q(9, 20), Q(11, 20))
    up = Cell(Q(1, 2), Q(1, 2), Q(11, 20), Q(9, 20))
    assert changes((Q(1, 2), Q(1, 2)), ((represented, down), (represented, up))) == (
        (Q(1, 40), -Q(1, 40), Q(0)),
        (Q(3, 40), -Q(3, 40), Q(0)),
    )
    assert Q(1, 40) - Q(3, 40) == -Q(1, 20)


def test_empty_and_incompatible_cover_are_conflicts():
    with pytest.raises(ValueError):
        changes((Q(1),), ())
    with pytest.raises(ValueError):
        changes((Q(1),), ((Cell(Q(3, 4), Q(1, 2), Q(0), Q(0)),),))
