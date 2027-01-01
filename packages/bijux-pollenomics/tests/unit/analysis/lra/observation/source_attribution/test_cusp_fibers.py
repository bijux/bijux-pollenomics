from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.source_attribution.cusp_fibers import (
    branch_svg,
    fiber_multiplicities,
    fold_coordinates,
)


def test_exact_distinct_fibers_and_multiplicities() -> None:
    assert fiber_multiplicities(Q(0), Q(1)) == (1,)
    assert fiber_multiplicities(Q(-3), Q(0)) == (1, 1, 1)
    assert fiber_multiplicities(Q(-3), Q(2)) == (1, 2)
    assert fiber_multiplicities(Q(0), Q(0)) == (3,)
    for t in (Q(-1), Q(-1, 2), Q(1, 2), Q(1)):
        u, w = fold_coordinates(t)
        assert fiber_multiplicities(u, w) == (1, 2)
        assert t**3 + u * t == w
        assert 3 * t**2 + u == 0
    assert "polyline" in branch_svg()


def test_coordinates_must_be_exact() -> None:
    with pytest.raises(ValueError):
        fiber_multiplicities(0, Q(0))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        fold_coordinates(0.5)  # type: ignore[arg-type]
