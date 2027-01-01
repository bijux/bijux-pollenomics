"""Exact conditional controls for a shared Lyapunov certificate."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval
from bijux_pollenomics.analysis.ecology.uniform_stability import (
    UniformDecay,
    quadratic_candidate,
)


def test_common_shifted_equilibrium_energy_decays_uniformly() -> None:
    model = UniformDecay(Interval(F(-2), F(2)), Interval(F(1, 4), F(2)), F(1))
    assert model.derivative_upper(F(1, 2)) == F(-1, 8)
    for rate in (F(1, 4), F(1), F(2)):
        for equilibrium in (F(-2), F(0), F(2)):
            x = equilibrium + F(1, 2)
            actual = 2 * (x - equilibrium) * (-rate * (x - equilibrium))
            assert actual <= model.derivative_upper(F(1, 2))


def test_unstable_parameter_and_inconclusive_candidate_are_distinct() -> None:
    with pytest.raises(ValueError, match="positive rate"):
        UniformDecay(Interval(F(0), F(0)), Interval(F(-1), F(1)), F(1))
    # x'=+x has V'=2x²>0 for x != 0, an explicit unstable member.
    assert 2 * F(1, 2) ** 2 > 0
    assert not quadratic_candidate(F(-1), F(1))
    assert quadratic_candidate(F(1), F(1))
    with pytest.raises(ValueError):
        UniformDecay(Interval(F(0), F(0)), Interval(F(1), F(2)), F(0))
