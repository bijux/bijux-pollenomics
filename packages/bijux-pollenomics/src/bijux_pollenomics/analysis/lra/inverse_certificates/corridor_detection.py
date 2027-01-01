"""Exact separation of finite synthetic corridor and null families."""

from fractions import Fraction

State = tuple[Fraction, ...]


def _validate_state(state: State, size: int) -> None:
    if len(state) != size or any(
        not isinstance(v, Fraction) or not 0 <= v <= 1 for v in state
    ):
        raise ValueError("states must be aligned exact cover fractions in [0, 1]")


def separation(
    null: tuple[State, ...], alternative: tuple[State, ...], kernels: tuple[State, ...]
) -> Fraction:
    """Minimum L∞ response distance over all finite joint null/alternative pairs."""
    if not kernels or not kernels[0] or not null or not alternative:
        raise ValueError("nonempty states and receiver kernels are required")
    size = len(kernels[0])
    for state in (*null, *alternative, *kernels):
        _validate_state(state, size)
    if any(sum(k, Fraction(0)) != 1 for k in kernels):
        raise ValueError("receiver kernels must each sum to one")

    def response(state: State, kernel: State) -> Fraction:
        return sum((a * b for a, b in zip(state, kernel, strict=True)), Fraction(0))

    return min(
        max(abs(response(a, k) - response(b, k)) for k in kernels)
        for a in alternative
        for b in null
    )


def minimum_max_run(states: tuple[tuple[bool, ...], ...]) -> int:
    """Worst maximum contiguous run under finite one-dimensional classifications."""
    if (
        not states
        or not states[0]
        or any(
            len(s) != len(states[0]) or any(type(v) is not bool for v in s)
            for s in states
        )
    ):
        raise ValueError("nonempty aligned boolean classifications required")

    def longest(state: tuple[bool, ...]) -> int:
        current = best = 0
        for value in state:
            current = current + 1 if value else 0
            best = max(best, current)
        return best

    return min(longest(state) for state in states)
