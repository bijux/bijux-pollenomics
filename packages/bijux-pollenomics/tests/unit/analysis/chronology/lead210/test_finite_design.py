"""Independent finite controls, not evidence about a sediment core."""

from dataclasses import replace
from fractions import Fraction as F
from itertools import product
import math

import pytest

from bijux_pollenomics.analysis.chronology.lead210.finite_design import (
    FiniteDesign,
    Model,
    _upper_sqrt,
    compare_families,
)


def design() -> FiniteDesign:
    return FiniteDesign(
        depths=(F(0), F(1), F(2)),
        null_intercepts=(F(0),),
        null_slopes=(F(-1),),
        change_intercepts=(F(0),),
        change_slopes=(F(-1),),
        slope_changes=(F(1),),
        breakpoints=(F(1),),
        variance=F(1),
    )


def test_one_breakpoint_within_support_has_exact_separation_and_error_floor() -> None:
    result = compare_families(design())
    assert result.null_means == (F(0), F(-1), F(-2))
    assert result.change_means == (F(0), F(-1), F(-1))
    assert result.pairs_checked == 1
    assert result.squared_mean_distance == F(1)
    assert result.squared_standardized_distance == F(1)
    assert result.minimax_error_lower_bound == F(1, 4)
    assert result.variance_status == "known_positive_variance"
    # For this single Gaussian pair, the equal-prior optimum is known; the
    # conservative bound must not exceed that independently computed value.
    equal_prior_error = math.erfc(1 / (2 * math.sqrt(2))) / 2
    assert float(result.minimax_error_lower_bound) <= equal_prior_error


def test_unknown_breakpoint_includes_outside_support_and_can_remove_separation() -> (
    None
):
    result = compare_families(replace(design(), breakpoints=(F(1), F(3))))
    assert result.pairs_checked == 2
    assert result.change_model.breakpoint == 3
    assert result.squared_mean_distance == 0
    assert result.minimax_error_lower_bound == F(1, 2)


def test_all_declared_nuisance_and_breakpoint_combinations_are_examined() -> None:
    item = replace(
        design(),
        null_intercepts=(F(0), F(1)),
        null_slopes=(F(-1), F(-2)),
        change_intercepts=(F(1), F(0)),
        change_slopes=(F(-2), F(-1)),
        slope_changes=(F(1), F(-1)),
        breakpoints=(F(1), F(2)),
    )
    result = compare_families(item)
    independent = []
    for a, b, c, d, delta, tau in product(
        item.null_intercepts,
        item.null_slopes,
        item.change_intercepts,
        item.change_slopes,
        item.slope_changes,
        item.breakpoints,
    ):
        left = [a + b * x for x in item.depths]
        right = [c + d * x + delta * max(F(0), x - tau) for x in item.depths]
        independent.append(
            sum(((p - q) ** 2 for p, q in zip(left, right, strict=True)), F(0))
        )
    assert result.pairs_checked == len(independent) == 64
    assert result.squared_mean_distance == min(independent) == 0
    reversed_design = replace(
        item, change_intercepts=tuple(reversed(item.change_intercepts))
    )
    assert compare_families(reversed_design) == result


def test_continuity_at_breakpoint_and_a_change_outside_support() -> None:
    model = Model(F(2), F(-1), F(3), F(1))
    assert model.means((F(1),))[0] == F(1)
    assert model.means((F(2),))[0] == F(3)
    outside = replace(design(), breakpoints=(F(3),))
    result = compare_families(outside)
    assert result.null_means == result.change_means


def test_zero_variance_and_unknown_variance_remain_distinct() -> None:
    deterministic = compare_families(replace(design(), variance=F(0)))
    assert deterministic.variance_status == "deterministic_disjoint"
    assert deterministic.minimax_error_lower_bound == 0
    overlap = compare_families(replace(design(), variance=F(0), breakpoints=(F(3),)))
    assert overlap.variance_status == "deterministic_overlap"
    assert overlap.minimax_error_lower_bound == F(1, 2)
    unknown = compare_families(replace(design(), variance=None))
    assert unknown.variance_status == "variance_unavailable"
    assert unknown.squared_standardized_distance is None
    assert unknown.minimax_error_lower_bound is None


def test_square_root_rounding_is_outward() -> None:
    for value in (F(0), F(1, 4), F(2, 7), F(4), F(123, 11)):
        upper = _upper_sqrt(value)
        assert upper**2 >= value
        if upper:
            assert (upper - F(1, 2**64)) ** 2 < value or upper == F(1, 2**64)


@pytest.mark.parametrize("delta", [F(1, 2), F(1), F(2), F(3)])
def test_error_floor_is_conservative_against_simple_gaussian_pair(delta: F) -> None:
    result = compare_families(replace(design(), slope_changes=(delta,)))
    assert result.squared_standardized_distance == delta**2
    assert result.minimax_error_lower_bound is not None
    optimum = math.erfc(float(delta) / (2 * math.sqrt(2))) / 2
    assert float(result.minimax_error_lower_bound) <= optimum


@pytest.mark.parametrize(
    "change",
    [
        {"depths": (F(1), F(0))},
        {"depths": (F(0), F(0))},
        {"depths": (F(-1), F(0))},
        {"depths": (F(0), 1)},
        {"slope_changes": (F(0),)},
        {"breakpoints": (F(-1),)},
        {"variance": F(-1)},
        {"variance": True},
    ],
)
def test_invalid_designs_refuse(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(design(), **change)
