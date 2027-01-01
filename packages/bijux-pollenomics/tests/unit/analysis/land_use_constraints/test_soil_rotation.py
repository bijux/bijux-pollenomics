"""Exact finite controls for soil recovery and conversion scheduling."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.land_use_constraints.soil_rotation import (
    Cell,
    Plan,
    feasible_plans,
)


def test_recovery_required_to_meet_a_later_target() -> None:
    plans = feasible_plans(
        (Cell(1, True),),
        depletion=1,
        recovery=1,
        max_state=1,
        yield_by_state=(F(0), F(1)),
        targets=(F(1), F(0), F(1)),
        imports=(F(0),) * 3,
    )
    assert tuple(p.actions for p in plans) == (
        (("cultivate",), ("fallow",), ("cultivate",)),
    )
    assert min(p.fallow_years for p in plans) == 1


def test_conversion_and_imports_change_feasible_minimum() -> None:
    def run(targets: tuple[F, ...], imports: tuple[F, ...]) -> tuple[Plan, ...]:
        return feasible_plans(
            (Cell(1, True), Cell(1, False)),
            depletion=1,
            recovery=1,
            max_state=1,
            yield_by_state=(F(0), F(1)),
            targets=targets,
            imports=imports,
        )

    without = run((F(1), F(1)), (F(0), F(0)))
    with_import = run((F(1), F(1)), (F(0), F(1)))
    assert min(p.converted for p in without) == 1
    assert min(p.converted for p in with_import) == 0
    assert run((F(3), F(0)), (F(0), F(0))) == ()


def test_no_unqualified_incomplete_certificate() -> None:
    with pytest.raises(ValueError, match="cap"):
        feasible_plans(
            (Cell(1, True),),
            depletion=0,
            recovery=0,
            max_state=1,
            yield_by_state=(F(0), F(1)),
            targets=(F(0), F(0)),
            imports=(F(0), F(0)),
            max_expansions=1,
        )


def test_periodic_mean_balance_does_not_ensure_feasible_order() -> None:
    plans = feasible_plans(
        (Cell(1, True),),
        depletion=1,
        recovery=1,
        max_state=1,
        yield_by_state=(F(0), F(1)),
        targets=(F(0),) * 4,
        imports=(F(0),) * 4,
    )
    histories = {p.actions for p in plans}
    assert (("cultivate",), ("fallow",), ("cultivate",), ("fallow",)) in histories
    assert (("cultivate",), ("cultivate",), ("fallow",), ("fallow",)) not in histories


def test_zero_depletion_and_zero_recovery_are_distinct() -> None:
    renewable = feasible_plans(
        (Cell(1, True),),
        depletion=0,
        recovery=1,
        max_state=1,
        yield_by_state=(F(0), F(1)),
        targets=(F(1), F(1)),
        imports=(F(0), F(0)),
    )
    exhausted = feasible_plans(
        (Cell(1, True),),
        depletion=1,
        recovery=0,
        max_state=1,
        yield_by_state=(F(0), F(1)),
        targets=(F(1), F(1)),
        imports=(F(0), F(0)),
    )
    assert len(renewable) == 1
    assert exhausted == ()
    reserve = feasible_plans(
        (Cell(1, True),),
        depletion=1,
        recovery=0,
        max_state=1,
        yield_by_state=(F(0), F(1)),
        targets=(F(1),),
        imports=(F(0),),
    )
    assert tuple(p.actions for p in reserve) == ((("cultivate",),),)
