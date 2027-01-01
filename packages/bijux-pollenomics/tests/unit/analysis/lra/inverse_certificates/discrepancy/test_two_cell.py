"""Exact lower/upper fibers and finite primal–dual witnesses."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.discrepancy.two_cell import (
    History,
    Interval,
    balanced_pair,
    change_bounds,
    dual_lower,
    one_receiver,
)


def test_primal_dual_and_area_support() -> None:
    assert one_receiver(F(1, 2), F(1, 2)) == (
        Interval(F(0), F(1)),
        Interval(F(0), F(1)),
        Interval(F(0), F(1)),
    )
    assert one_receiver(F(1, 2), F(0)) == (
        Interval(F(1, 2), F(1, 2)),
        Interval(F(0), F(1)),
        Interval(F(1, 4), F(3, 4)),
    )
    result = one_receiver(F(1, 2), F(1, 4))
    assert result is not None
    assert result[2].low == dual_lower(F(1, 2), F(1, 4), F(1, 2)) == F(1, 8)
    assert one_receiver(None, F(1)) is None
    with pytest.raises(ValueError):
        one_receiver(F(1, 2), F(-1))


def test_regularized_joint_discrepancy_identifies_mean_not_cells() -> None:
    assert balanced_pair(F(1, 2), F(1, 2), F(1, 2)) == (
        Interval(F(0), F(1)),
        Interval(F(0), F(1)),
        F(1, 2),
    )
    # Independently bounded discrepancies at the same two sites allow means 0 and 1.
    assert (F(0) + F(0)) / 2 == 0 and (F(1) + F(1)) / 2 == 1


def test_joint_change_witnesses_and_missing_fiber() -> None:
    up = History("up", (F(0), F(0)), (F(1), F(1)), F(1, 2), F(-1, 2))
    down = History("down", (F(1), F(1)), (F(0), F(0)), F(-1, 2), F(1, 2))
    stable = History("stable", (F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)), F(0), F(0))
    family = (up, down, stable)
    assert change_bounds(family, F(1, 2), F(1, 2), F(1, 2)) == (
        F(-1),
        F(1),
        ("down",),
        ("up",),
    )
    assert change_bounds(family, F(1, 2), F(1, 2), F(0)) == (
        F(0),
        F(0),
        ("stable",),
        ("stable",),
    )
    assert change_bounds(family, F(3), F(1, 2), F(1, 2)) is None
    with pytest.raises(ValueError):
        change_bounds((), F(0), F(0), F(1))


def test_joint_robust_increase_and_attaining_primal_values() -> None:
    first = History("first", (F(1, 4), F(0)), (F(3, 4), F(1)), F(0), F(0))
    second = History("second", (F(1, 4), F(1)), (F(3, 4), F(1)), F(0), F(0))
    assert change_bounds((first, second), F(1, 4), F(3, 4), F(0)) == (
        F(1, 4),
        F(3, 4),
        ("second",),
        ("first",),
    )
    # y=1/2, |d|≤1/4: the endpoint fields meet y=x1+d exactly.
    assert F(1, 4) + F(1, 4) == F(1, 2)
    assert (F(1, 4) + F(0)) / 2 == dual_lower(F(1, 2), F(1, 4), F(1, 2)) == F(1, 8)
    assert F(3, 4) - F(1, 4) == F(1, 2)
    assert (F(3, 4) + F(1)) / 2 == F(7, 8)


def test_dual_never_exceeds_grid_primal_and_recovers_illustrated_optimum() -> None:
    # Independent exhaustive grid: all selected feasible (x1,x2,d) obey the
    # observation constraint and each dual multiplier is a valid lower bound.
    grid = tuple(F(i, 4) for i in range(5))
    for y in grid:
        for b in grid:
            for lam in (F(-1), F(0), F(1, 4), F(1, 2), F(1)):
                lower = dual_lower(y, b, lam)
                for x1 in grid:
                    d = y - x1
                    if abs(d) <= b:
                        for x2 in grid:
                            assert lower <= (x1 + x2) / 2
            result = one_receiver(y, b)
            assert result is not None
            lam_star = F(1, 2) if y > b else F(0)
            assert dual_lower(y, b, lam_star) == result[2].low


def test_history_generator_is_refused_instead_of_exhausted() -> None:
    witness = History("stable", (F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)), F(0), F(0))
    with pytest.raises(ValueError):
        change_bounds((item for item in (witness,)), F(1, 2), F(1, 2), F(0))  # type: ignore[arg-type]
    assert change_bounds((witness,), F(1, 2), F(1, 2), F(0)) is not None
