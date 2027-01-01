"""Finite-universe upper confidence bounds for missed detected taxa."""

from __future__ import annotations

from fractions import Fraction
from math import comb


def unseen_upper_bound(
    universe: int,
    observed: int,
    replicates: int,
    minimum_detection: Fraction,
    alpha: Fraction,
) -> int:
    """Bound unseen taxa under independent detection of taxa and replicates.

    The simultaneous union bound applies to every subset of the known finite
    universe. Observed taxa must be correctly identified present taxa (no false
    positives). The actual number of present taxa need not be known.
    """
    if (
        any(
            isinstance(v, bool) or not isinstance(v, int)
            for v in (universe, observed, replicates)
        )
        or universe < 0
        or not 0 <= observed <= universe
        or replicates < 1
    ):
        raise ValueError(
            "Provide a finite universe, observed count and positive replicate count"
        )
    if (
        not isinstance(minimum_detection, Fraction)
        or not 0 <= minimum_detection <= 1
        or not isinstance(alpha, Fraction)
        or not 0 < alpha < 1
    ):
        raise ValueError("Detection and error bounds must be exact probabilities")
    remaining = universe - observed
    miss = (1 - minimum_detection) ** replicates
    for k in range(remaining):
        if comb(universe, k + 1) * miss ** (k + 1) <= alpha:
            return k
    return remaining
