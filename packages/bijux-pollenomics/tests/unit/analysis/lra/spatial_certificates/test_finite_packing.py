"""Check finite Fano controls and physical support refusals."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.finite_packing import (
    fano_lower_bound,
)


def test_identical_and_informative_observation_laws() -> None:
    states = (F(0), F(1, 3), F(2, 3), F(1))
    assert fano_lower_bound(states, ("same",) * 4, F(1, 6)) == F(1, 2)
    assert fano_lower_bound(states, ("a", "a", "b", "b"), F(1, 6)) == 0
    assert fano_lower_bound(states, ("a", "b", "c", "d"), F(1, 6)) == 0
    # Enumerating all possible constant decoders gives index error 3/4.
    assert F(3, 4) >= fano_lower_bound(states, ("same",) * 4, F(1, 6))


def test_nonphysical_and_degenerate_packings_are_refused() -> None:
    with pytest.raises(ValueError):
        fano_lower_bound((F(0),), ("a",), F(1, 10))
    with pytest.raises(ValueError):
        fano_lower_bound((F(-1), F(1)), ("a", "b"), F(1, 2))
    with pytest.raises(ValueError, match="separated"):
        fano_lower_bound((F(0), F(1, 10)), ("a", "b"), F(1, 10))
