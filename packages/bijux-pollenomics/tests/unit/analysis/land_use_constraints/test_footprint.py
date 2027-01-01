"""Finite footprint certificates preserve joint histories and area units."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.land_use_constraints.footprint import bounds


def test_reuse_rotation_and_area_time() -> None:
    base = bounds(
        (F(1), F(1)), ((F(1), F(1)),) * 2, turnover=(F(2),), area_time=(F(2), F(2))
    )
    assert base is not None
    assert (base.min_union.union, base.max_union.union) == (1, 2)
    assert (base.min_intersection.intersection, base.max_intersection.intersection) == (
        0,
        1,
    )
    rotation = (((True, False), (False, True)),) * 2
    required = bounds(
        (F(1), F(1)), ((F(1), F(1)),) * 2, turnover=(F(2),), allowed_patterns=rotation
    )
    assert (
        required is not None
        and required.min_union.union == required.max_union.union == 2
    )
    assert (
        bounds(
            (F(1), F(1)),
            ((F(2), F(2)),) * 2,
            turnover=(F(2),),
            allowed_patterns=rotation,
        )
        is None
    )


def test_three_period_pairwise_bounds_and_missing_period() -> None:
    # Even pairwise intersection one leaves the triple intersection at zero or one.
    result = bounds(
        (F(1),) * 4,
        ((F(2), F(2)),) * 3,
        turnover=(F(4), F(4)),
        pairwise=((0, 1, F(1), F(1)), (0, 2, F(1), F(1)), (1, 2, F(1), F(1))),
    )
    assert result is not None
    assert (
        result.min_intersection.intersection,
        result.max_intersection.intersection,
    ) == (0, 1)
    missing = bounds(
        (F(1),) * 2, ((F(1), F(1)), (F(0), F(2)), (F(1), F(1))), turnover=(F(2), F(2))
    )
    assert missing is not None and missing.min_intersection.intersection == 0
    assert bounds((F(1),) * 2, ((F(0), F(0)), (F(2), F(2))), turnover=(F(1),)) is None


def test_search_is_not_an_incomplete_certificate() -> None:
    with pytest.raises(ValueError, match="search cap"):
        bounds((F(1),) * 4, ((F(0), F(4)),) * 4, turnover=(F(4),) * 3, max_histories=10)
    with pytest.raises(ValueError):
        bounds(
            (F(1),),
            ((F(0), F(1)),),
            turnover=(),
            allowed_patterns=(((True,), (True,)),),
        )


def test_unhashable_pattern_refused() -> None:
    with pytest.raises(ValueError, match="Boolean patterns"):
        bounds((F(1),), ((F(0), F(1)),), turnover=(), allowed_patterns=(([True],),))  # type: ignore[arg-type]
