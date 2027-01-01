"""Labor and cumulative conversion are conditional on explicit finite inputs."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.land_use_constraints.conversion_capacity import (
    Cell,
    maximum_newly_cultivated,
)


def run(
    cells,
    labor,
    demand=None,
    *,
    cap=None,
    competing=None,
    durations=None,
    patterns=None,
):
    n = len(labor)
    return maximum_newly_cultivated(
        cells,
        tuple(map(F, labor)),
        tuple(map(F, demand or (0,) * n)),
        (F(0),) * n,
        flow_capacity=tuple(map(F, cap or (100,) * n)),
        competing_flow=tuple(map(F, competing or (0,) * n)),
        durations=tuple(map(F, durations or (1,) * n)),
        patterns=patterns,
    )


def test_labor_and_production_are_joint_constraints():
    cells = (Cell(F(1), F(1), F(0), F(1)),) * 2
    assert run(cells, (0,)).upper == 0
    assert run(cells, (1,)).upper == 1
    assert run(cells, (2,)).upper == 2
    assert run(cells, (1,), (2,)) is None
    free = (Cell(F(1), F(0), F(0), F(1)),)
    assert run(free, (0,), (1,)).upper == 1
    maintained = (Cell(F(1), F(0), F(1), F(1)),)
    assert run(maintained, (0,), (1,)) is None


def test_gross_reconversion_and_competing_flow():
    cell = (Cell(F(1), F(0), F(0), F(1)),)
    paths = (((True, False, True),),)
    result = run(cell, (0, 0, 0), cap=(1, 1, 1), patterns=paths)
    assert result is not None and result.upper == 1 and result.witness.gross_inflow == 2
    assert (
        run(cell, (0, 0, 0), cap=(1, 1, 1), competing=(1, 0, 0), patterns=paths) is None
    )
    assert (
        run(cell, (0, 0, 0), cap=(1, 1, 1), durations=(F(1, 2), 1, 1), patterns=paths)
        is None
    )


def test_incomplete_enumeration_refused():
    cell = Cell(F(1), F(0), F(0), F(0))
    with pytest.raises(ValueError, match="search cap"):
        maximum_newly_cultivated(
            (cell,) * 8,
            (F(1),) * 8,
            (F(0),) * 8,
            (F(0),) * 8,
            flow_capacity=(F(1),) * 8,
            competing_flow=(F(0),) * 8,
            durations=(F(1),) * 8,
            max_histories=100,
        )
