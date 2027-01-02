"""Exact controls for reparameterizing a synthetic age-depth history."""

from fractions import Fraction

Q = Fraction
Point = tuple[Q, Q]


def validate_warp(points: tuple[Point, ...]) -> None:
    """Require a retained strictly increasing clock with fixed endpoint support."""
    if (
        not isinstance(points, tuple)
        or len(points) < 2
        or any(
            not isinstance(p, tuple)
            or len(p) != 2
            or any(type(value) is not Q for value in p)
            for p in points
        )
        or points[0][0] != points[0][1]
        or points[-1][0] != points[-1][1]
        or any(
            left[0] >= right[0] or left[1] >= right[1]
            for left, right in zip(points, points[1:], strict=False)
        )
    ):
        raise ValueError(
            "a strictly increasing exact clock with fixed endpoints is required"
        )


def map_time(points: tuple[Point, ...], value: Q, *, inverse: bool = False) -> Q:
    """Evaluate the piecewise-linear clock or its inverse on the same support."""
    validate_warp(points)
    if type(value) is not Q or type(inverse) is not bool:
        raise ValueError("an exact time and explicit direction are required")
    axis = tuple((y, x) for x, y in points) if inverse else points
    for (x0, y0), (x1, y1) in zip(axis, axis[1:], strict=False):
        if x0 <= value <= x1:
            return y0 + (value - x0) * (y1 - y0) / (x1 - x0)
    raise ValueError("time is outside the clock support")


def bp_rate_bounds(pairs: tuple[tuple[Q, Q], ...]) -> tuple[Q, Q]:
    """Bound depth-rate / age-depth-rate over retained joint derivative pairs."""
    if (
        not isinstance(pairs, tuple)
        or not pairs
        or any(
            not isinstance(p, tuple)
            or len(p) != 2
            or any(type(value) is not Q for value in p)
            or p[1] <= 0
            for p in pairs
        )
    ):
        raise ValueError(
            "nonempty exact joint rates with positive age-depth rate required"
        )
    rates = tuple(depth_rate / age_rate for depth_rate, age_rate in pairs)
    return min(rates), max(rates)


def calendar_rate_bounds(pairs: tuple[tuple[Q, Q], ...]) -> tuple[Q, Q]:
    """Convert the jointly admitted BP rates to forward-calendar rates."""
    low, high = bp_rate_bounds(pairs)
    return -high, -low


def transformed_ramp_integral(points: tuple[Point, ...]) -> Q:
    """Integrate the synthetic x(t)=t/2 after its change of clock on [0,2]."""
    validate_warp(points)
    if points[0] != (Q(0), Q(0)) or points[-1] != (Q(2), Q(2)):
        raise ValueError("the synthetic ramp is defined only on [0,2]")
    return sum(
        (
            (x1 * x1 - x0 * x0) / 4 * (y1 - y0) / (x1 - x0)
            for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False)
        ),
        Q(0),
    )


def coupled_integral_bounds(
    scenarios: tuple[tuple[tuple[Point, ...], Q, Q], ...],
) -> tuple[Q, Q, int, int]:
    """Optimize exact cover-time integrals over a retained paired scenario family."""
    if not isinstance(scenarios, tuple) or not scenarios:
        raise ValueError("a retained nonempty joint scenario family is required")
    results: list[Q] = []
    for scenario in scenarios:
        if not isinstance(scenario, tuple) or len(scenario) != 3:
            raise ValueError(
                "each scenario must retain a clock, cover slope and endpoint"
            )
        points, slope, endpoint = scenario
        validate_warp(points)
        if (
            type(slope) is not Q
            or type(endpoint) is not Q
            or slope < 0
            or points[0] != (Q(0), Q(0))
            or not 0 <= endpoint <= points[-1][0]
            or slope * endpoint > 1
        ):
            raise ValueError("the paired physical ramp and endpoint are unsupported")
        integral = Q(0)
        for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
            if endpoint <= x0:
                break
            stop = min(endpoint, x1)
            integral += slope * (stop * stop - x0 * x0) / 2 * (y1 - y0) / (x1 - x0)
        results.append(integral)
    low, high = min(results), max(results)
    return low, high, results.index(low), results.index(high)
