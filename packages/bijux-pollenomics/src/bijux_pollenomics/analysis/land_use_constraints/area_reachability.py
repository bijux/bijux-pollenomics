"""Exact one-dimensional land-area reachability under rate limits."""

from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


def _intersect(a: Interval, b: Interval) -> Interval | None:
    lower, upper = max(a.lower, b.lower), min(a.upper, b.upper)
    return Interval(lower, upper) if lower <= upper else None


def _extend(interval: Interval, limit: Fraction) -> Interval:
    return Interval(interval.lower - limit, interval.upper + limit)


def reachable_intervals(
    observations: tuple[Interval, ...], limits: tuple[Fraction, ...]
) -> tuple[Interval, ...] | None:
    """Return sharp pointwise feasible ranges, or None for an empty joint set."""
    if (
        not observations
        or len(limits) != len(observations) - 1
        or any(
            not isinstance(a, Interval) or a.lower < 0 or a.upper > 1
            for a in observations
        )
        or any(type(limit) is not Fraction or limit < 0 for limit in limits)
    ):
        raise ValueError(
            "Unit-area observations and nonnegative exact rate limits are required"
        )
    forward = [observations[0]]
    for observation, limit in zip(observations[1:], limits, strict=True):
        result = _intersect(observation, _extend(forward[-1], limit))
        if result is None:
            return None
        forward.append(result)
    result_ranges = forward.copy()
    for i in range(len(limits) - 1, -1, -1):
        result = _intersect(forward[i], _extend(result_ranges[i + 1], limits[i]))
        if result is None:
            return None
        result_ranges[i] = result
    return tuple(result_ranges)


def attaining_path(
    observations: tuple[Interval, ...],
    limits: tuple[Fraction, ...],
    index: int,
    value: Fraction,
) -> tuple[Fraction, ...]:
    """Construct one full trajectory attaining a value in a feasible range."""
    ranges = reachable_intervals(observations, limits)
    if ranges is None:
        raise ValueError("The joint trajectory set is empty")
    if (
        type(index) is not int
        or not 0 <= index < len(ranges)
        or type(value) is not Fraction
    ):
        raise ValueError("A valid target index and exact value are required")
    if not ranges[index].lower <= value <= ranges[index].upper:
        raise ValueError("Target value is outside the feasible range")
    path = [Fraction(0)] * len(ranges)
    path[index] = value
    for i in range(index - 1, -1, -1):
        overlap = _intersect(
            ranges[i], Interval(path[i + 1] - limits[i], path[i + 1] + limits[i])
        )
        assert overlap is not None
        path[i] = overlap.lower
    for i in range(index + 1, len(ranges)):
        overlap = _intersect(
            ranges[i],
            Interval(path[i - 1] - limits[i - 1], path[i - 1] + limits[i - 1]),
        )
        assert overlap is not None
        path[i] = overlap.lower
    return tuple(path)
