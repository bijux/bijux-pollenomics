"""Exact binary count probabilities for a declared target-or-cap protocol."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Literal


@dataclass(frozen=True)
class StoppedCountProbability:
    """One unordered stopped statistic and its exact model probability."""

    target_count: int
    other_count: int
    cause: Literal["target", "cap"]
    probability: Fraction


def _validate(probability: Fraction, target: int, cap: int) -> None:
    if type(probability) is not Fraction or not 0 <= probability <= 1:
        raise ValueError("target probability must be an exact fraction in [0, 1]")
    if type(target) is not int or type(cap) is not int or target < 1 or cap < 1:
        raise ValueError("a positive target and total cap are required")


def stopped_count_probability(
    *, probability: Fraction, target: int, cap: int, target_count: int, other_count: int
) -> StoppedCountProbability:
    """Sum IID binary paths for a specified stopped count statistic.

    Stop as soon as the target count is reached or the total reaches the cap;
    reaching both together is classified as target. Counts do not retain order.
    """
    _validate(probability, target, cap)
    if (
        type(target_count) is not int
        or type(other_count) is not int
        or target_count < 0
        or other_count < 0
    ):
        raise ValueError("observed counts must be nonnegative integers")
    total = target_count + other_count
    if target_count == target and target <= total <= cap:
        cause: Literal["target", "cap"] = "target"
        path_count = math.comb(total - 1, target - 1)
    elif target_count < target and total == cap:
        cause = "cap"
        path_count = math.comb(total, target_count)
    else:
        raise ValueError("counts are incompatible with the declared stopping rule")
    value = path_count * probability**target_count * (1 - probability) ** other_count
    return StoppedCountProbability(target_count, other_count, cause, value)


def stopped_path_probability(
    path: tuple[bool, ...], *, probability: Fraction, target: int, cap: int
) -> Fraction:
    """Evaluate one ordered path, refusing missing or post-stop observations."""
    _validate(probability, target, cap)
    if not path or any(type(value) is not bool for value in path):
        raise ValueError("a nonempty binary observation path is required")
    successes = 0
    for index, observed in enumerate(path, 1):
        successes += observed
        stopped = successes == target or index == cap
        if stopped and index != len(path):
            raise ValueError("observations continue after the declared stop")
    if successes != target and len(path) != cap:
        raise ValueError("observed path ends before the declared stop")
    return probability**successes * (1 - probability) ** (len(path) - successes)
