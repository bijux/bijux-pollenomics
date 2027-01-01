"""Finite minimax lower bounds for opposing scientific histories."""

from __future__ import annotations

from fractions import Fraction

from .experiments import Matrix, probability_rows
from .risk_neighborhood import total_variation


def minimax_error_lower_bound(
    positive: Matrix, nonpositive: Matrix
) -> tuple[Fraction, tuple[tuple[int, int], ...]]:
    """Bound max(type-I, type-II) risk over nonempty finite law families.

    For each opposing pair, max(error0,error1) >= (1-TV)/2. The strongest
    bound comes from a pair of minimum total variation; this does not certify
    an achievable procedure for the composite families.
    """
    probability_rows(positive)
    probability_rows(nonpositive)
    if len(positive[0]) != len(nonpositive[0]):
        raise ValueError("History families must share one observation axis")
    pairs = tuple(
        (i, j, total_variation(a, b))
        for i, a in enumerate(positive)
        for j, b in enumerate(nonpositive)
    )
    separation = min(distance for _, _, distance in pairs)
    witnesses = tuple((i, j) for i, j, distance in pairs if distance == separation)
    return (1 - separation) / 2, witnesses
