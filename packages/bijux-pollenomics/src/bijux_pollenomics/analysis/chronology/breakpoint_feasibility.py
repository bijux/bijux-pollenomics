"""Exact feasible breakpoints for one positive piecewise-linear chronology."""

from dataclasses import dataclass
from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


@dataclass(frozen=True, slots=True)
class DatedControl:
    """Age interval at a known depth, in the same orientation as the slopes."""

    depth: Fraction
    age: Interval


def _intersection(first: Interval, second: Interval) -> Interval | None:
    lower, upper = max(first.lower, second.lower), min(first.upper, second.upper)
    return Interval(lower, upper) if lower <= upper else None


def _condition(
    domain: Interval, intercept: Fraction, coefficient: Fraction, target: Interval
) -> Interval | None:
    if coefficient == 0:
        return domain if target.lower <= intercept <= target.upper else None
    first = (target.lower - intercept) / coefficient
    second = (target.upper - intercept) / coefficient
    return _intersection(domain, Interval(min(first, second), max(first, second)))


def feasible_breakpoints(
    *,
    depth_limit: Fraction,
    origin_age: Fraction,
    upper_slope: Fraction,
    lower_slope: Fraction,
    controls: tuple[DatedControl, ...],
) -> tuple[Interval, ...]:
    """Return every feasible breakpoint for fixed positive age-per-depth slopes.

    Each dated control constrains the same breakpoint and origin. A breakpoint
    at either endpoint permits a zero-width segment; no extrapolation is used.
    """
    parameters = (depth_limit, origin_age, upper_slope, lower_slope)
    if (
        any(type(value) is not Fraction for value in parameters)
        or depth_limit <= 0
        or upper_slope <= 0
        or lower_slope <= 0
    ):
        raise ValueError("Positive rational depth and slopes are required")
    if any(
        type(control.depth) is not Fraction or not 0 <= control.depth <= depth_limit
        for control in controls
    ):
        raise ValueError("Every dated control must be within the depth domain")
    domains = [Interval(Fraction(0), depth_limit)]
    for control in controls:
        candidates = []
        for domain in domains:
            above = _intersection(domain, Interval(Fraction(0), control.depth))
            if above is not None:
                allowed = _condition(
                    above,
                    origin_age + lower_slope * control.depth,
                    upper_slope - lower_slope,
                    control.age,
                )
                if allowed is not None:
                    candidates.append(allowed)
            below = _intersection(domain, Interval(control.depth, depth_limit))
            if below is not None:
                allowed = _condition(
                    below,
                    origin_age + upper_slope * control.depth,
                    Fraction(0),
                    control.age,
                )
                if allowed is not None:
                    candidates.append(allowed)
        domains = []
        for candidate in sorted(candidates, key=lambda value: value.lower):
            if domains and candidate.lower <= domains[-1].upper:
                domains[-1] = Interval(
                    domains[-1].lower, max(domains[-1].upper, candidate.upper)
                )
            else:
                domains.append(candidate)
    return tuple(domains)
