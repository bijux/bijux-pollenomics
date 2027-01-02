"""Finite weighted coverage selection on declared disjoint spatial atoms."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True)
class CoverageSelection:
    """Greedy and exhaustive coverage for one finite candidate roster."""

    greedy_receivers: tuple[str, ...]
    greedy_weight: Fraction
    optimal_receivers: tuple[str, ...]
    optimal_weight: Fraction
    guaranteed_fraction: Fraction


def select_coverage(
    atom_weights: tuple[Fraction, ...],
    receivers: tuple[tuple[str, tuple[bool, ...]], ...],
    budget: int,
) -> CoverageSelection:
    """Compare deterministic greedy selection with an exact finite optimum.

    Weights may combine atom area and independently specified nonnegative
    importance. Every receiver uses the same atom axis; these declared supports
    do not establish source identity, biological independence or national
    representativeness. The exhaustive certificate is limited to 16 candidates.
    """
    if (
        not isinstance(atom_weights, tuple)
        or not atom_weights
        or any(type(weight) is not Fraction or weight < 0 for weight in atom_weights)
        or not isinstance(receivers, tuple)
        or not 1 <= len(receivers) <= 16
        or type(budget) is not int
        or not 1 <= budget <= len(receivers)
    ):
        raise ValueError(
            "nonnegative exact weights, bounded candidates and budget required"
        )
    for entry in receivers:
        if (
            not isinstance(entry, tuple)
            or len(entry) != 2
            or not isinstance(entry[0], str)
            or not entry[0]
            or entry[0] != entry[0].strip()
            or not isinstance(entry[1], tuple)
            or len(entry[1]) != len(atom_weights)
            or any(type(covered) is not bool for covered in entry[1])
        ):
            raise ValueError("receiver identity and atom support are invalid")
    if len({entry[0] for entry in receivers}) != len(receivers):
        raise ValueError("receiver identities must be unique")
    by_name = dict(receivers)

    def score(selection: tuple[str, ...]) -> Fraction:
        return sum(
            (
                weight
                for index, weight in enumerate(atom_weights)
                if any(by_name[name][index] for name in selection)
            ),
            Fraction(),
        )

    chosen: tuple[str, ...] = ()
    for _ in range(budget):
        remaining = sorted(set(by_name) - set(chosen))
        selected = min(remaining, key=lambda name: (-score((*chosen, name)), name))
        chosen = (*chosen, selected)
    best = min(
        combinations(sorted(by_name), budget), key=lambda names: (-score(names), names)
    )
    guarantee = 1 - (Fraction(budget - 1, budget) ** budget)
    return CoverageSelection(chosen, score(chosen), best, score(best), guarantee)
