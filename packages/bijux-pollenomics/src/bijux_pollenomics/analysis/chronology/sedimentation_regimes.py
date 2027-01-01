"""A finite sedimentation-regime likelihood with shared accumulated age.

Rates and dated-control likelihoods are declared model inputs.  The finite
state model does not establish physical regime changes or hiatuses.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from itertools import pairwise


def likelihood(
    rates: tuple[Fraction, ...],
    depths: tuple[Fraction, ...],
    initial: tuple[Fraction, ...],
    transition: tuple[tuple[Fraction, ...], ...],
    emissions: tuple[Mapping[Fraction, Fraction] | None, ...],
) -> Fraction:
    """Evaluate the exact likelihood of finite dated controls.

    Each state supplies the age increment per unit depth in that interval;
    transition occurs at the next interval boundary. A mapping is the
    conditional likelihood of the observed date at an accumulated age, and
    None represents a missing date. Dates are conditionally independent given
    the path under this model; shared measurement errors require another law.
    """
    n = len(rates)
    if not n or any(not isinstance(r, Fraction) or r <= 0 for r in rates):
        raise ValueError("rates must be positive rational ages per depth")
    if (
        not depths
        or len(depths) != len(emissions)
        or any(not isinstance(d, Fraction) for d in depths)
        or depths[0] <= 0
        or any(a >= b for a, b in pairwise(depths))
    ):
        raise ValueError("depths must be strictly increasing positive rationals")
    if (
        len(initial) != n
        or len(transition) != n
        or any(len(row) != n for row in transition)
    ):
        raise ValueError("state probabilities do not match rates")
    for row in (initial, *transition):
        if any(not isinstance(p, Fraction) or p < 0 for p in row) or sum(row) != 1:
            raise ValueError("state probabilities must be rational and normalized")
    for emission in emissions:
        if emission is not None and any(
            not isinstance(age, Fraction)
            or age <= 0
            or not isinstance(p, Fraction)
            or not 0 <= p <= 1
            for age, p in emission.items()
        ):
            raise ValueError("invalid dated-control likelihood")
    frontier = {(state, Fraction(0)): initial[state] for state in range(n)}
    previous_depth = Fraction(0)
    for index, depth in enumerate(depths):
        next_frontier: dict[tuple[int, Fraction], Fraction] = {}
        for (state, previous_age), probability in frontier.items():
            age = previous_age + rates[state] * (depth - previous_depth)
            emission = emissions[index]
            weight = probability * (
                emission.get(age, Fraction(0)) if emission is not None else 1
            )
            if index == len(depths) - 1:
                key = (state, age)
                next_frontier[key] = next_frontier.get(key, Fraction(0)) + weight
            else:
                for next_state, p in enumerate(transition[state]):
                    key = (next_state, age)
                    next_frontier[key] = (
                        next_frontier.get(key, Fraction(0)) + weight * p
                    )
        frontier = next_frontier
        previous_depth = depth
    return sum(frontier.values(), Fraction(0))
