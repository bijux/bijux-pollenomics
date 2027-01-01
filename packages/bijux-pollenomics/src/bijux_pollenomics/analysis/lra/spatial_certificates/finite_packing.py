"""Exact Fano controls for a finite, equiprobable deterministic experiment."""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
from itertools import combinations


def fano_lower_bound(
    states: tuple[Fraction, ...], labels: tuple[str, ...], delta: Fraction
) -> Fraction:
    """Bound P(|estimate − state| >= delta) for the declared finite packing."""
    count = len(states)
    if (
        count <= 1
        or count & (count - 1)
        or len(labels) != count
        or any(not isinstance(x, Fraction) or not 0 <= x <= 1 for x in states)
    ):
        raise ValueError(
            "A power-of-two collection of unit-bounded exact states is required"
        )
    if (
        not isinstance(delta, Fraction)
        or delta <= 0
        or any(abs(a - b) < 2 * delta for a, b in combinations(states, 2))
    ):
        raise ValueError("States must be separated by at least twice positive delta")
    if any(not isinstance(label, str) or not label for label in labels):
        raise ValueError("Every state requires an observation label")
    sizes = Counter(labels).values()
    if any(size & (size - 1) for size in sizes):
        raise ValueError(
            "Exact binary entropy requires power-of-two observation fibers"
        )
    conditional_entropy = sum(
        (Fraction(size, count) * (size.bit_length() - 1) for size in sizes), Fraction()
    )
    return max(Fraction(), (conditional_entropy - 1) / (count.bit_length() - 1))
