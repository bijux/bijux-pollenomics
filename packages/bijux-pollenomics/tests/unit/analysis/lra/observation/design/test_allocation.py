"""Joint-law allocation checks preserve shared calibration uncertainty."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.design.allocation import (
    Atom,
    Candidate,
    allocations,
    calibration_example,
    synthetic_frontier_svg,
)


def test_calibration_limited_frontier_and_correlated_errors() -> None:
    candidates, atoms = calibration_example()
    _, zero = allocations(candidates, atoms, F(0))
    assert len(zero) == 1 and zero[0].names == () and zero[0].expected_loss == F(1, 4)
    designs, optimum = allocations(candidates, atoms, F(2))
    assert all(d.expected_loss == F(3, 16) for d in optimum)
    assert {d.names for d in optimum} == {
        ("lake-a", "ppe-a"),
        ("lake-a", "ppe-b"),
        ("lake-b", "ppe-a"),
        ("lake-b", "ppe-b"),
    }
    only_cal = next(d for d in designs if d.names == ("ppe-a", "ppe-b"))
    assert only_cal.expected_loss == F(1, 4)
    assert "2: 3/16" in synthetic_frontier_svg()


def test_geometry_limited_and_unobservable_target() -> None:
    candidates = (
        Candidate("lake-a", "lake", F(1)),
        Candidate("lake-b", "lake", F(1)),
        Candidate("ppe", "calibration", F(1)),
    )
    atoms = tuple(
        Atom(F(int(x)), f"z-{int(z)}", (z, x, z), F(1, 4))
        for x in (False, True)
        for z in (False, True)
    )
    _, optimum = allocations(candidates, atoms, F(1))
    assert [d.names for d in optimum] == [("lake-b",)] and optimum[0].expected_loss == 0
    null = tuple(
        Atom(a.target, a.nuisance, (a.observations[0],) * 3, a.mass) for a in atoms
    )
    _, unresolved = allocations(candidates, null, F(3))
    assert unresolved[0].expected_loss == F(1, 4)
    with pytest.raises(ValueError):
        allocations(candidates, atoms, F(-1))
    with pytest.raises(ValueError):
        allocations(candidates, atoms[:-1], F(1))
