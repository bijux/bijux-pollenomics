from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.land_cover.fixed_support import (
    Bound,
    Cell,
    Scenario,
    bounds,
)


def test_different_coverage_uses_one_fixed_frame() -> None:
    cells = (
        Cell("lost", F(1, 2), (F(1, 2), F(1, 2)), (F(0), F(1))),
        Cell("gained", F(1, 2), (F(0), F(1)), (F(1, 2), F(1, 2))),
    )
    family = (
        Scenario("decrease", ((F(1, 2), F(0)), (F(1), F(1, 2)))),
        Scenario("increase", ((F(1, 2), F(1)), (F(0), F(1, 2)))),
        Scenario("conflict", ((F(0), F(0)), (F(0), F(0)))),
    )
    assert bounds(cells, family) == Bound(
        F(-1, 2), F(1, 2), ("decrease",), ("increase",)
    )
    assert bounds(cells, (family[-1],)) is None
    with pytest.raises(ValueError):
        bounds(iter(cells), family)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        bounds(cells, iter(family))  # type: ignore[arg-type]


def test_unobserved_support_and_zero_weight() -> None:
    cells = (
        Cell("land", F(1), (F(0), F(1)), (F(0), F(1))),
        Cell("zero-area", F(0), (F(0), F(1)), (F(0), F(1))),
    )
    family = (
        Scenario("down", ((F(1), F(0)), (F(0), F(1)))),
        Scenario("up", ((F(0), F(1)), (F(1), F(0)))),
    )
    assert bounds(cells, family) == Bound(F(-1), F(1), ("down",), ("up",))
    with pytest.raises(ValueError):
        bounds((Cell("invalid", F(1), (F(1), F(0)), (F(0), F(1))),), family)
