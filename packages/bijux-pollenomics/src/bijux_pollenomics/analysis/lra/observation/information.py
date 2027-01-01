"""Exact multinomial information for positive finite deposition vectors."""

from __future__ import annotations

from fractions import Fraction

from .experiments import Matrix


def normalized_information(
    deposition: tuple[Fraction, ...], derivatives: Matrix, total_count: int
) -> Matrix:
    """Return local expected Fisher information under a multinomial law."""
    if not deposition or any(not isinstance(x, Fraction) or x <= 0 for x in deposition):
        raise ValueError("Every deposition component must be a positive exact fraction")
    if (
        len(derivatives) != len(deposition)
        or not derivatives[0]
        or any(len(row) != len(derivatives[0]) for row in derivatives)
    ):
        raise ValueError("One common derivative axis is required for each taxon")
    if any(not isinstance(x, Fraction) for row in derivatives for x in row):
        raise ValueError("Derivatives must be exact fractions")
    if (
        isinstance(total_count, bool)
        or not isinstance(total_count, int)
        or total_count < 0
    ):
        raise ValueError("Count must be a nonnegative integer")
    total = sum(deposition, Fraction())
    axes = len(derivatives[0])
    total_gradient = tuple(
        sum((row[j] for row in derivatives), Fraction()) for j in range(axes)
    )
    score = tuple(
        tuple(row[j] / d - total_gradient[j] / total for j in range(axes))
        for d, row in zip(deposition, derivatives, strict=True)
    )
    return tuple(
        tuple(
            total_count
            * sum(
                (
                    deposition[k] / total * score[k][i] * score[k][j]
                    for k in range(len(deposition))
                ),
                Fraction(),
            )
            for j in range(axes)
        )
        for i in range(axes)
    )
