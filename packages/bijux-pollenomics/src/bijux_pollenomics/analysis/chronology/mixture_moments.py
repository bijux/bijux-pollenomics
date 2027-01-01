"""Exact outer bounds for moments of a finite chronology mixture.

The caller must establish that each component integral is enclosed, including
its tails. These arithmetic bounds do not certify those input enclosures.
"""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Interval:
    """Closed rational interval."""

    lower: Fraction
    upper: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.lower) is not Fraction
            or type(self.upper) is not Fraction
            or self.lower > self.upper
        ):
            raise ValueError("An ordered rational interval is required")


def _square_bounds(value: Interval) -> Interval:
    low_square = min(value.lower * value.lower, value.upper * value.upper)
    if value.lower <= 0 <= value.upper:
        low_square = Fraction(0)
    return Interval(
        low_square, max(value.lower * value.lower, value.upper * value.upper)
    )


@dataclass(frozen=True, slots=True)
class Component:
    """Externally certified bounds on conditional E[q] and E[q²]."""

    mean: Interval
    second_moment: Interval
    tail_bounded: bool

    def __post_init__(self) -> None:
        if self.tail_bounded is not True:
            raise ValueError("An integration bound including the tail is required")
        if self.second_moment.lower < 0 or (
            self.second_moment.upper < _square_bounds(self.mean).lower
        ):
            raise ValueError("The component moment bounds are inconsistent")


@dataclass(frozen=True, slots=True)
class Mixture:
    """One jointly admitted state, with exact normalized conditional weights."""

    weights: tuple[Fraction, ...]
    components: tuple[Component, ...]

    def __post_init__(self) -> None:
        if (
            not self.weights
            or len(self.weights) != len(self.components)
            or any(
                type(weight) is not Fraction or weight < 0 for weight in self.weights
            )
            or sum(self.weights, Fraction(0)) != 1
        ):
            raise ValueError(
                "Mixture weights must be nonnegative and sum exactly to one"
            )


@dataclass(frozen=True, slots=True)
class MomentEnclosure:
    """Outer bounds for one joint state; variance is not a sharpness claim."""

    mean: Interval
    second_moment: Interval
    variance: Interval


def enclose_moments(state: Mixture) -> MomentEnclosure:
    """Propagate conditional moment bounds using exact rational arithmetic."""

    def weighted(attribute: str) -> Interval:
        intervals = tuple(
            getattr(component, attribute) for component in state.components
        )
        return Interval(
            sum(
                (
                    weight * item.lower
                    for weight, item in zip(state.weights, intervals, strict=True)
                ),
                Fraction(0),
            ),
            sum(
                (
                    weight * item.upper
                    for weight, item in zip(state.weights, intervals, strict=True)
                ),
                Fraction(0),
            ),
        )

    mean = weighted("mean")
    second = weighted("second_moment")
    squared_mean = _square_bounds(mean)
    upper = second.upper - squared_mean.lower
    if upper < 0:
        raise ValueError("The joint mixture moment bounds are inconsistent")
    variance = Interval(max(Fraction(0), second.lower - squared_mean.upper), upper)
    return MomentEnclosure(mean, second, variance)


def enclose_joint_states(states: tuple[Mixture, ...]) -> tuple[MomentEnclosure, ...]:
    """Keep finite joint alternatives separate, without inventing probabilities."""
    if not states:
        raise ValueError("At least one jointly admitted mixture is required")
    return tuple(enclose_moments(state) for state in states)
