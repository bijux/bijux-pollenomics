"""Exact fixed-reference controls for coordinated indicator residuals."""

from fractions import Fraction
from itertools import product
from math import ceil, factorial, prod

from .forward_residuals import ResidualInput


def joint_positive_reference(
    record: ResidualInput, group: tuple[str, ...], probabilities: tuple[Fraction, ...]
) -> Fraction:
    """Probability that every named prediction exceeds its observed proportion.

    The multinomial reference and predictions must be fixed independently of
    the count vector for an inferential interpretation. This function does not
    establish that assumption or perform a multiple-testing correction.
    """
    if (
        not group
        or any(not isinstance(name, str) for name in group)
        or len(set(group)) != len(group)
        or any(name not in record.taxa for name in group)
    ):
        raise ValueError("group must contain distinct named taxa on the matched axis")
    if (
        len(probabilities) != len(record.taxa)
        or any(not isinstance(p, Fraction) or p < 0 for p in probabilities)
        or sum(probabilities, Fraction(0)) != 1
    ):
        raise ValueError("reference probabilities must be exact and closed")
    n = record.effort
    if n > 500:
        raise ValueError("exact reference supports at most 500 counts")
    indices = tuple(record.taxa.index(name) for name in group)
    # n_i / N < predicted_i, so the largest allowed count is ceil(N p_i) − 1.
    limits = tuple(min(n, ceil(n * record.predicted[i]) - 1) for i in indices)
    if any(limit < 0 for limit in limits):
        return Fraction(0)
    if prod(limit + 1 for limit in limits) > 100_000:
        raise ValueError("exact reference state space exceeds 100000")
    other = 1 - sum((probabilities[i] for i in indices), Fraction(0))
    result = Fraction(0)
    for counts in product(*(range(limit + 1) for limit in limits)):
        remaining = n - sum(counts)
        if remaining < 0:
            continue
        coefficient = factorial(n) // (
            factorial(remaining) * prod(factorial(count) for count in counts)
        )
        mass = Fraction(coefficient) * other**remaining
        for i, count in zip(indices, counts, strict=True):
            mass *= probabilities[i] ** count
        result += mass
    return result
