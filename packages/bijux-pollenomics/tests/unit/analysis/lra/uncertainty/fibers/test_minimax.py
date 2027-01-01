from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.uncertainty.fibers.minimax import (
    State,
    fiber_range,
    modulus,
)


def test_zero_noise_nonidentification_and_finite_widening() -> None:
    states = (State("A", Q(0), Q(0)), State("B", Q(0), Q(1)), State("C", Q(1), Q(2)))
    assert fiber_range(states, Q(0), Q(0)) == (Q(0), Q(1))
    assert modulus(states, Q(0)) == 1
    assert fiber_range(states, Q(1, 2), Q(1, 2)) == (Q(0), Q(2))
    assert modulus(states, Q(1)) == 2
    assert fiber_range(states, Q(3), Q(1, 2)) is None


def test_restricted_observation_domain_can_break_modulus_equality() -> None:
    states = (State("A", Q(0), Q(0)), State("C", Q(1), Q(2)))
    assert modulus(states, Q(1)) / 2 == 1
    assert fiber_range(states, Q(0), Q(1, 2)) == (Q(0), Q(0))
    assert fiber_range(states, Q(1), Q(1, 2)) == (Q(2), Q(2))
    with pytest.raises(ValueError):
        modulus(states, Q(-1))
    with pytest.raises(ValueError):
        fiber_range((), Q(0), Q(0))
