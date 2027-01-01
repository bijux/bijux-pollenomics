"""Exact finite response operators for stated sediment-mixing models."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction


def _values(values: Sequence[Fraction], *, name: str) -> tuple[Fraction, ...]:
    result = tuple(values)
    if not result or any(not isinstance(value, Fraction) for value in result):
        raise ValueError(f"{name} must contain exact rational values")
    return result


def probability_kernel(values: Sequence[Fraction]) -> tuple[Fraction, ...]:
    """Validate a nonnegative, normalized discrete delay or mixing kernel."""
    kernel = _values(values, name="Kernel")
    if any(value < 0 for value in kernel) or sum(kernel) != 1:
        raise ValueError("Kernel must be nonnegative and sum to one")
    return kernel


def full_convolution(
    signal: Sequence[Fraction], kernel: Sequence[Fraction]
) -> tuple[Fraction, ...]:
    """Return the complete zero-extended linear convolution without truncation."""
    x = _values(signal, name="Signal")
    k = _values(kernel, name="Kernel")
    result = [Fraction(0)] * (len(x) + len(k) - 1)
    for i, value in enumerate(x):
        for j, weight in enumerate(k):
            result[i + j] += value * weight
    return tuple(result)


def circular_convolution(
    signal: Sequence[Fraction], kernel: Sequence[Fraction]
) -> tuple[Fraction, ...]:
    """Convolve on a periodic finite grid whose size is the signal length."""
    x = _values(signal, name="Signal")
    k = _values(kernel, name="Kernel")
    if len(x) != len(k):
        raise ValueError("Periodic signal and kernel must share a grid")
    return tuple(
        sum((k[j] * x[(i - j) % len(x)] for j in range(len(x))), Fraction(0))
        for i in range(len(x))
    )


def tracer_rank(tracers: Sequence[Sequence[Fraction]]) -> int:
    """Compute the exact rank of the stacked periodic tracer response map."""
    profiles = tuple(_values(profile, name="Tracer") for profile in tracers)
    if not profiles or any(len(p) != len(profiles[0]) for p in profiles):
        raise ValueError("Tracers must share a nonempty grid")
    n = len(profiles[0])
    matrix = [[p[(i - j) % n] for j in range(n)] for p in profiles for i in range(n)]
    rank = 0
    for col in range(n):
        pivot = next((i for i in range(rank, len(matrix)) if matrix[i][col]), None)
        if pivot is None:
            continue
        matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        factor = matrix[rank][col]
        matrix[rank] = [value / factor for value in matrix[rank]]
        for row in range(rank + 1, len(matrix)):
            factor = matrix[row][col]
            matrix[row] = [
                a - factor * b for a, b in zip(matrix[row], matrix[rank], strict=True)
            ]
        rank += 1
    return rank


def matching_factorizations(
    observed: Sequence[Fraction],
    candidates: Sequence[tuple[Sequence[Fraction], Sequence[Fraction]]],
) -> tuple[int, ...]:
    """Identify candidate kernel pairs producing the complete observed response."""
    response = _values(observed, name="Observed response")
    if not candidates:
        raise ValueError("At least one candidate factorization is required")
    matches = []
    for index, (ecological, sediment) in enumerate(candidates):
        eco = probability_kernel(ecological)
        sed = probability_kernel(sediment)
        if full_convolution(eco, sed) == response:
            matches.append(index)
    return tuple(matches)
