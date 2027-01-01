"""Exact finite design bounds for synthetic log-activity observations.

A profile is a continuous broken line in mass depth, not an inferred sediment
accumulation history. All candidate sets are explicitly finite; the result
makes no assertion about intermediate parameters or a real lead-210 source.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import isqrt


@dataclass(frozen=True, slots=True)
class FiniteDesign:
    """Declared synthetic parameter rosters for one measurement design.

    Depths and breakpoints use the same mass-depth unit; activity is represented
    on a dimensionless log scale. With positive variance, errors are independent
    centered Gaussian with one known variance shared by both model families.
    """

    depths: tuple[Fraction, ...]
    null_intercepts: tuple[Fraction, ...]
    null_slopes: tuple[Fraction, ...]
    change_intercepts: tuple[Fraction, ...]
    change_slopes: tuple[Fraction, ...]
    slope_changes: tuple[Fraction, ...]
    breakpoints: tuple[Fraction, ...]
    variance: Fraction | None

    def __post_init__(self) -> None:
        axes = (
            self.depths,
            self.null_intercepts,
            self.null_slopes,
            self.change_intercepts,
            self.change_slopes,
            self.slope_changes,
            self.breakpoints,
        )
        if any(
            type(axis) is not tuple
            or not axis
            or any(type(value) is not Fraction for value in axis)
            or len(set(axis)) != len(axis)
            for axis in axes
        ):
            raise ValueError("Every design axis requires distinct exact fractions")
        if (
            len(self.depths) < 2
            or tuple(sorted(self.depths)) != self.depths
            or self.depths[0] < 0
        ):
            raise ValueError("Mass depths must be ordered, distinct and nonnegative")
        if min(self.breakpoints) < 0 or Fraction(0) in self.slope_changes:
            raise ValueError("Breakpoints must be nonnegative and changes nonzero")
        if self.variance is not None and (
            type(self.variance) is not Fraction or self.variance < 0
        ):
            raise ValueError(
                "Variance must be an exact nonnegative fraction or unavailable"
            )
        null_count = len(self.null_intercepts) * len(self.null_slopes)
        change_count = (
            len(self.change_intercepts)
            * len(self.change_slopes)
            * len(self.slope_changes)
            * len(self.breakpoints)
        )
        if null_count * change_count > 1_000_000:
            raise ValueError("Finite comparison exceeds the declared enumeration limit")


@dataclass(frozen=True, slots=True)
class Model:
    """One declared line or continuous one-breakpoint alternative."""

    intercept: Fraction
    slope: Fraction
    slope_change: Fraction
    breakpoint: Fraction

    def means(self, depths: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
        return tuple(
            self.intercept
            + self.slope * depth
            + self.slope_change * max(Fraction(0), depth - self.breakpoint)
            for depth in depths
        )


@dataclass(frozen=True, slots=True)
class DetectionBound:
    """The closest declared pair and a conditional minimax-error lower bound."""

    null_model: Model
    change_model: Model
    null_means: tuple[Fraction, ...]
    change_means: tuple[Fraction, ...]
    pairs_checked: int
    squared_mean_distance: Fraction
    squared_standardized_distance: Fraction | None
    minimax_error_lower_bound: Fraction | None
    variance_status: str


def _upper_sqrt(value: Fraction, *, bits: int = 64) -> Fraction:
    """Round a nonnegative square root outward to an exact dyadic fraction."""
    if value < 0:
        raise ValueError("Square-root input must be nonnegative")
    scale = 1 << bits
    scaled_numerator = value.numerator * scale * scale
    floor = isqrt(scaled_numerator // value.denominator)
    if floor * floor * value.denominator != scaled_numerator:
        floor += 1
    return Fraction(floor, scale)


def compare_families(design: FiniteDesign) -> DetectionBound:
    """Enumerate all declared pairs and bound worst-case detection error.

    The risk is the larger of the worst null false-positive probability and the
    worst alternative false-negative probability. For positive known variance,
    Pinsker's inequality bounds its minimum from below by
    max(0, (1 - sqrt(d² / 4)) / 2), where d² is the minimum squared
    standardized mean distance. This is a lower bound, not an achievable test.
    """
    nulls = tuple(
        Model(intercept, slope, Fraction(0), Fraction(0))
        for intercept, slope in product(
            sorted(design.null_intercepts), sorted(design.null_slopes)
        )
    )
    changes = tuple(
        Model(intercept, slope, change, breakpoint)
        for intercept, slope, change, breakpoint in product(
            sorted(design.change_intercepts),
            sorted(design.change_slopes),
            sorted(design.slope_changes),
            sorted(design.breakpoints),
        )
    )
    best = None
    count = 0
    for null, change in product(nulls, changes):
        left, right = null.means(design.depths), change.means(design.depths)
        distance = sum(
            ((a - b) ** 2 for a, b in zip(left, right, strict=True)), Fraction(0)
        )
        count += 1
        if best is None or distance < best[0]:
            best = (distance, null, change, left, right)
    assert best is not None
    distance, null, change, left, right = best
    standardized = None
    error_floor = None
    if design.variance is None:
        status = "variance_unavailable"
    elif design.variance == 0:
        status = "deterministic_overlap" if distance == 0 else "deterministic_disjoint"
        error_floor = Fraction(1, 2) if distance == 0 else Fraction(0)
    else:
        status = "known_positive_variance"
        standardized = distance / design.variance
        error_floor = max(Fraction(0), (1 - _upper_sqrt(standardized / 4)) / 2)
    return DetectionBound(
        null, change, left, right, count, distance, standardized, error_floor, status
    )
