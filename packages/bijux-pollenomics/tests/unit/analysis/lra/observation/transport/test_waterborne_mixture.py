"""Conditional shared-panel water-input and tipping controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.transport.waterborne_mixture import (
    Panel,
)


def test_zero_proportional_and_opposed_water_input() -> None:
    panel = Panel(("a", "b"), (F(3), F(1)))
    assert panel.mixture(F(0), None) == (F(3, 4), F(1, 4))
    assert panel.mixture(F(4), (F(3, 4), F(1, 4))) == (F(3, 4), F(1, 4))
    opposed = (F(0), F(1))
    assert panel.first_equal_flux("a", "b", opposed) == 2
    assert panel.mixture(F(2), opposed) == (F(1, 2), F(1, 2))
    assert panel.mixture(F(4), opposed) == (F(3, 8), F(5, 8))
    assert panel.first_equal_flux("a", "b", (F(1, 2), F(1, 2))) is None


def test_unknown_water_profile_and_invalid_panels_refused() -> None:
    panel = Panel(("a", "b"), (F(3), F(1)))
    with pytest.raises(ValueError, match="known panel"):
        panel.mixture(F(1), None)
    with pytest.raises(ValueError, match="same panel"):
        panel.mixture(F(1), (F(1, 2), F(1, 4)))
    with pytest.raises(ValueError, match="distinct"):
        Panel(("a", "a"), (F(1), F(1)))
    with pytest.raises(ValueError, match="distinct named"):
        panel.first_equal_flux("a", "missing", (F(1, 2), F(1, 2)))
