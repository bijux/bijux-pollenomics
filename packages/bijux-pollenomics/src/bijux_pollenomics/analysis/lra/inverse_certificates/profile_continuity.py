"""Exact value-function controls for changing feasible correspondences."""

from fractions import Fraction
from typing import Literal


def profile_minimum(
    observation: Fraction, case: Literal["jump", "continuous", "empty"]
) -> Fraction:
    """Minimize L(t)=t over one of two explicit nonempty compact fibers.

    On [0,1], the jump fiber is {0,1} at zero and {1} elsewhere;
    the continuous fiber is [observation,1]. These are mathematical controls,
    not a profile API for the maintained common-cover estimator.
    """
    if not isinstance(observation, Fraction) or not 0 <= observation <= 1:
        raise ValueError("observation must be an exact value in [0,1]")
    if case == "jump":
        return Fraction(0) if observation == 0 else Fraction(1)
    if case == "continuous":
        return observation
    if case == "empty":
        raise ValueError("profile infeasible: empty fiber")
    raise ValueError("unknown correspondence")
