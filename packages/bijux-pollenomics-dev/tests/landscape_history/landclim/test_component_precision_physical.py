"""Check exact feasibility where rounding intervals cross physical boundaries."""

import csv
from fractions import Fraction
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.component_precision import (
    FIELDS,
    SOURCE,
    _display,
    joint_rounding,
)
from bijux_pollenomics_dev.landscape_history.landclim.component_precision_physical import (
    Constraint,
    Vector,
    _strictly_feasible,
    _vertices,
    joint_physical_rounding,
)


def test_zero_boundary_has_physical_witness_and_open_extrema() -> None:
    displays = dict.fromkeys(FIELDS, "0.000000")
    result = joint_physical_rounding(displays)
    assert result["feasible_residual_range"] == {
        "lower": "-1/2000000",
        "lower_inclusive": False,
        "upper": "1/2000000",
        "upper_inclusive": False,
    }
    w = {k: Fraction(v) for k, v in result["witness"].items()}
    assert all(_display(w[k]) == value for k, value in displays.items())
    assert 0 <= w["older_al_percent"] <= w["older_ol_percent"] <= 100
    assert 0 <= w["younger_al_percent"] <= w["younger_ol_percent"] <= 100
    assert w["ol_change_pp"] - w["al_change_pp"] == w["noncereal_change_pp"]


def test_exact_physical_solver_matches_independent_interior_projection() -> None:
    displays = dict(
        zip(
            FIELDS,
            (
                "2.000000",
                "1.000000",
                "0.500000",
                "0.250000",
                "-1.000000",
                "-0.250000",
                "-0.750000",
            ),
            strict=True,
        )
    )
    assert (
        joint_physical_rounding(displays)["feasible_residual_range"]
        == joint_rounding(displays)["feasible_residual_range"]
    )


def test_incompatible_cover_is_refused() -> None:
    displays = dict(
        zip(
            FIELDS,
            (
                "0.000000",
                "0.000000",
                "1.000000",
                "1.000000",
                "0.000000",
                "0.000000",
                "0.000000",
            ),
            strict=True,
        )
    )
    with pytest.raises(ValueError, match="jointly incompatible"):
        joint_physical_rounding(displays)


def test_degenerate_point_and_strict_boundary_exclusion() -> None:
    axes: tuple[Vector, ...] = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))
    constraints: list[Constraint] = []
    for axis in axes:
        negative: Vector = (-axis[0], -axis[1], -axis[2], -axis[3])
        constraints.extend(((axis, Fraction(0), False), (negative, Fraction(0), False)))
    feasible = tuple(constraints) + (((1, 0, 0, 0), Fraction(1), True),)
    point = _vertices(feasible)
    assert point == {(Fraction(0),) * 4}
    assert _strictly_feasible(point, feasible)
    excluded = tuple(constraints) + (((1, 0, 0, 0), Fraction(0), True),)
    assert _vertices(excluded) == point
    assert not _strictly_feasible(point, excluded)


def test_exact_polytope_matches_every_interior_row_and_endpoint() -> None:
    root = Path(__file__).resolve().parents[5]
    with (root / SOURCE / "component-change.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    checked = 0
    for row in rows:
        if row["status"] != "available":
            continue
        displays = {k: _display(Fraction(row[k])) for k in FIELDS}
        try:
            expected = joint_rounding(displays)
        except ValueError as error:
            if str(error).startswith("Display intervals do not guarantee"):
                continue
            raise
        actual = joint_physical_rounding(displays)
        assert actual["feasible_residual_range"] == expected["feasible_residual_range"]
        checked += 1
    assert checked == 31
