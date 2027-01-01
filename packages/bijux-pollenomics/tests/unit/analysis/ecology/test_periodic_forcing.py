"""Analytic controls for a periodically forced contracting model."""

from decimal import Decimal, localcontext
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


def _decimal_fixed(model: SeasonalModel) -> float:
    def exact(value: F) -> Decimal:
        return Decimal(value.numerator) / Decimal(value.denominator)

    with localcontext() as context:
        context.prec = 700
        a = exact(model.rate * model.duration_a)
        b = exact(model.rate * model.duration_b)
        first, second = exact(model.target_a), exact(model.target_b)
        qa, qb = (-a).exp(), (-b).exp()
        return float((first * (1 - qa) * qb + second * (1 - qb)) / (1 - qa * qb))


@pytest.mark.parametrize("target", [F(0), F(1)])
def test_equal_endpoint_targets_remain_exactly_invariant(target: F) -> None:
    model = SeasonalModel(F(1), F(1, 50), F(1, 100), target, target)
    fixed = model.periodic_initial()
    assert fixed == float(target)
    assert model.period_map(fixed) == fixed
    assert model.mean == target


@pytest.mark.parametrize(
    ("duration_a", "duration_b", "target_a", "target_b"),
    [
        (F(1, 50), F(1, 100), F(0), F(1)),
        (F(1, 50), F(1, 100), F(1), F(0)),
        (F(1, 10**100), F(1, 10**100), F(0), F(1)),
        (F(1, 10**100), F(1), F(1), F(0)),
        (F(1, 10**300), F(1, 10**299), F(1), F(0)),
        (F(1000), F(1000), F(0), F(1)),
    ],
)
def test_fixed_point_agrees_with_independent_decimal_reference(
    duration_a: F, duration_b: F, target_a: F, target_b: F
) -> None:
    model = SeasonalModel(F(1), duration_a, duration_b, target_a, target_b)
    fixed = model.periodic_initial()
    assert 0 <= fixed <= 1
    assert fixed == pytest.approx(_decimal_fixed(model), rel=1e-13, abs=0)
    assert model.period_map(fixed) == pytest.approx(fixed, rel=1e-13, abs=0)


def test_subnormal_rational_exponents_are_refused_without_corrupting_mean() -> None:
    model = SeasonalModel(F(1), F(1, 10**323), F(1, 10**320), F(1), F(0))
    assert _decimal_fixed(model) == pytest.approx(1 / 1001, rel=1e-14)
    assert model.mean == F(1, 1001)
    with pytest.raises(ValueError, match="numerical domain"):
        model.periodic_initial()
    with pytest.raises(ValueError, match="numerical domain"):
        model.period_map(0.0)
