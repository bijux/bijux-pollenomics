"""Finite-grid sensitivity to a declared forest-decline constraint."""

from fractions import Fraction


def minimum_additional_disturbance(
    states: tuple[tuple[Fraction, ...], ...],
    natural_decline_limits: tuple[Fraction, ...],
) -> tuple[Fraction, tuple[Fraction, ...]]:
    """Minimize sum(d) over a finite set of joint forest trajectories.

    Each forest state is an exact fraction in [0, 1]. On transition t, assume
    F[t+1] >= F[t] - g[t] - d[t], with d[t] >= 0 and an independently
    attainable natural decline g[t] no greater than the supplied limit. This
    result is sharp only on the explicitly supplied finite state grid, not on
    unenumerated interval values or source-qualified ecological histories.
    """
    if (
        not states
        or len(natural_decline_limits) != len(states) - 1
        or any(not stage for stage in states)
        or any(
            type(value) is not Fraction or not 0 <= value <= 1
            for stage in states
            for value in stage
        )
        or any(
            type(value) is not Fraction or value < 0 for value in natural_decline_limits
        )
    ):
        raise ValueError(
            "Finite nonempty fractional states and nonnegative limits required"
        )
    paths: dict[Fraction, tuple[Fraction, tuple[Fraction, ...]]] = {
        value: (Fraction(0), (value,)) for value in states[0]
    }
    for choices, limit in zip(states[1:], natural_decline_limits, strict=True):
        next_paths: dict[Fraction, tuple[Fraction, tuple[Fraction, ...]]] = {}
        for target in choices:
            next_paths[target] = min(
                (cost + max(Fraction(0), previous - target - limit), path + (target,))
                for previous, (cost, path) in paths.items()
            )
        paths = next_paths
    return min(paths.values())
