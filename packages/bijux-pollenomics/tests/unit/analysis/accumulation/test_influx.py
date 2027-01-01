from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.accumulation.influx import Period, change_bounds


def test_peak_with_constant_influx_and_independent_rate_control():
    concentrations = (Q(1), Q(2), Q(1))
    constant = tuple(
        Period(c, r).influx()
        for c, r in zip(concentrations, (Q(2), Q(1), Q(2)), strict=True)
    )
    alternative = tuple(Period(c, Q(2)).influx() for c in concentrations)
    assert constant == (2, 2, 2)
    assert alternative == (2, 4, 2)


def test_joint_change_retains_pairing_and_refuses_invalid_rate():
    first = (Period(Q(1), Q(2)), Period(Q(2), Q(1)))
    second = (Period(Q(2), Q(1)), Period(Q(1), Q(2)))
    assert change_bounds((first, second)) == (0, 0)
    independent_outer = (Q(1) * Q(1) - Q(2) * Q(2), Q(2) * Q(2) - Q(1) * Q(1))
    assert independent_outer == (-3, 3)
    with pytest.raises(ValueError):
        Period(Q(1), Q(0)).influx()
    with pytest.raises(ValueError):
        change_bounds(())
