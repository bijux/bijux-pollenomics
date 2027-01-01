"""Finite multi-height source-contrast identification under shared calibration."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True)
class SourceState:
    """A feasible source vector and one calibration shared across heights."""

    source: tuple[Fraction, ...]
    calibration: Fraction


@dataclass(frozen=True)
class Height:
    """One declared height and its nonnegative linear response."""

    identity: str
    response: tuple[Fraction, ...]


def minimum_heights(
    states: tuple[SourceState, ...],
    heights: tuple[Height, ...],
    contrast: tuple[Fraction, ...],
    error: Fraction,
) -> tuple[tuple[str, ...], ...]:
    """Enumerate smallest height subsets separating every differing contrast."""
    if (
        not states
        or not contrast
        or len(heights) > 12
        or len({h.identity for h in heights}) != len(heights)
    ):
        raise ValueError(
            "Nonempty states and contrast and at most twelve distinct heights are required"
        )
    n = len(contrast)
    if (
        any(not isinstance(v, Fraction) for v in contrast)
        or not isinstance(error, Fraction)
        or error < 0
    ):
        raise ValueError("Contrast and noise bound must be exact fractions")
    if any(
        len(s.source) != n
        or any(not isinstance(v, Fraction) or not 0 <= v <= 1 for v in s.source)
        or not isinstance(s.calibration, Fraction)
        or s.calibration <= 0
        for s in states
    ):
        raise ValueError(
            "Source vectors and positive shared calibration must be qualified"
        )
    if any(
        not h.identity
        or len(h.response) != n
        or any(not isinstance(v, Fraction) or v < 0 for v in h.response)
        for h in heights
    ):
        raise ValueError(
            "Height responses must be named, nonnegative and on the source axis"
        )
    targets = tuple(
        sum((a * b for a, b in zip(s.source, contrast, strict=True)), Fraction())
        for s in states
    )
    predictions = tuple(
        tuple(
            s.calibration
            * sum(
                (a * b for a, b in zip(s.source, h.response, strict=True)), Fraction()
            )
            for h in heights
        )
        for s in states
    )
    different = tuple(
        (i, j)
        for i, j in combinations(range(len(states)), 2)
        if targets[i] != targets[j]
    )
    for count in range(len(heights) + 1):
        solutions = []
        for selection in combinations(range(len(heights)), count):
            if all(
                any(
                    abs(predictions[i][k] - predictions[j][k]) > 2 * error
                    for k in selection
                )
                for i, j in different
            ):
                solutions.append(tuple(heights[k].identity for k in selection))
        if solutions:
            return tuple(solutions)
    raise ValueError(
        "No declared height set identifies the contrast under the noise bound"
    )
