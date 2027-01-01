"""Analytic controls for a periodically forced contracting model."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.periodic_forcing import SeasonalModel


def test_periodic_orbit_contracts_and_has_exact_mean() -> None:
    model = SeasonalModel(F(1), F(1), F(1), F(0), F(1))
    fixed = model.periodic_initial()
    assert model.period_map(fixed) == pytest.approx(fixed)
    assert model.mean == F(1, 2)
    x = 0.0
    for _ in range(30):
        x = model.period_map(x)
    assert x == pytest.approx(fixed)
    assert model.period_map(1) > model.period_map(0)
    assert 0 <= fixed <= 1


def test_distinct_periods_can_share_phase_sampled_values() -> None:
    a = SeasonalModel(F(1), F(1), F(1), F(0), F(1))
    b = SeasonalModel(F(1, 2), F(2), F(2), F(0), F(1))
    assert a.periodic_initial() == pytest.approx(b.periodic_initial())
    assert a.mean == b.mean == F(1, 2)


def test_noncontractive_noninvariant_and_bad_initial_states_refused() -> None:
    with pytest.raises(ValueError):
        SeasonalModel(F(0), F(1), F(1), F(0), F(1))
    with pytest.raises(ValueError):
        SeasonalModel(F(1), F(1), F(1), F(0), F(2))
    with pytest.raises(ValueError):
        SeasonalModel(F(1), F(1), F(1), F(0), F(1)).period_map(1.1)


@pytest.mark.parametrize("rate", [F(10**400), F(1, 10**400)])
def test_unrepresentable_season_exponents_are_refused(rate: F) -> None:
    model = SeasonalModel(rate, F(1), F(1), F(0), F(1))
    assert model.mean == F(1, 2)
    with pytest.raises(ValueError, match="numerical domain"):
        model.period_map(0.5)
    with pytest.raises(ValueError, match="numerical domain"):
        model.periodic_initial()
