"""Synthetic Cox inference retains the point-process integral."""

from fractions import Fraction as F
from math import exp

import pytest

from bijux_pollenomics.analysis.lra.observation.selection.cox import State, posterior


def test_intensity_symmetry_and_independent_pollen() -> None:
    first = State(F(1, 4), F(1, 4), F(0), F(1), F(0))
    second = first.equivalent(F(1, 2), F(0), F(1))
    assert all(first.log_intensity(g) == second.log_intensity(g) for g in (F(0), F(1)))
    assert (first.cover(F(0)), second.cover(F(0))) == (F(1, 4), F(1, 2))
    # The location factors coincide, so a single independently qualified
    # positive pollen observation gives the posterior odds 1:2.
    result = posterior(
        (first, second), (F(1, 2), F(1, 2)), (F(0),), (F(1),), (1,), ((1, 1),)
    )
    assert result == pytest.approx((1 / 3, 2 / 3))


def test_joint_and_location_omission_differ_with_integral() -> None:
    low = State(F(1, 4), F(0), F(0), F(1), F(0))
    high = State(F(1, 2), F(0), F(0), F(1), F(0))
    args = ((low, high), (F(1, 2), F(1, 2)), (F(0),), (F(2),), (0,), ((0, 0),))
    actual = posterior(*args)
    expected_low = exp(-2 * exp(0.25))
    expected_high = exp(-2 * exp(0.5))
    assert actual[0] == pytest.approx(expected_low / (expected_low + expected_high))
    assert posterior(*args, include_selection=False) == pytest.approx((0.5, 0.5))
    with pytest.raises(ValueError, match="zero probability"):
        posterior(
            (State(F(0), F(0), F(0), F(0), F(0)),),
            (F(1),),
            (F(0),),
            (F(1),),
            (1,),
            ((1, 1),),
        )
    with pytest.raises(ValueError, match="unit interval"):
        posterior(
            (State(F(2), F(0), F(0), F(0), F(0)),),
            (F(1),),
            (F(0),),
            (F(1),),
            (1,),
            ((0, 0),),
        )


def test_unrepresentable_values_fail_explicitly() -> None:
    huge = State(F(1, 2), F(0), F(10**400), F(0), F(0))
    with pytest.raises(ValueError, match="numerical range"):
        posterior((huge,), (F(1),), (F(0),), (F(1),), (1,), ((0, 0),))
    tiny = State(F(1, 10**400), F(0), F(0), F(0), F(0))
    with pytest.raises(ValueError, match="numerical range"):
        posterior((tiny,), (F(1),), (F(0),), (F(1),), (1,), ((1, 1),))


def test_pollen_requires_a_sampled_site_in_the_cell() -> None:
    state = State(F(1, 2), F(0), F(0), F(0), F(0))
    with pytest.raises(ValueError, match="cell observations"):
        posterior((state,), (F(1),), (F(0),), (F(1),), (0,), ((1, 1),))
