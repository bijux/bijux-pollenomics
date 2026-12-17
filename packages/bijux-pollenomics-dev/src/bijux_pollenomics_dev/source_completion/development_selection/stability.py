"""Exact conditional score-box stability for finite development choices."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction

Key = tuple[str, str]


@dataclass(frozen=True)
class Stability:
    """Threshold and attaining rational witnesses for one represented winner."""

    winner: Key
    radius: Fraction | None
    competitor: Key | None
    tie_winner: Key | None
    tie_scores: tuple[tuple[Key, Fraction], ...]
    change_epsilon: Fraction | None
    change_winner: Key | None
    change_scores: tuple[tuple[Key, Fraction], ...]


def assess(scores: Mapping[Key, Fraction], groups: Mapping[Key, Key]) -> Stability:
    """Find the exact score-box threshold under declared equality groups.

    A group represents exactly equal scores under all allowed perturbations.
    Other groups may vary independently in [0, 1] by at most the same epsilon.
    Keys use the underlying selector's candidate/spatial lexical tie rule.
    This does not assert that real score errors have this dependence or size.
    """
    if not scores or set(scores) != set(groups):
        raise ValueError("a nonempty matched candidate and group roster is required")
    for key, score in scores.items():
        if (
            len(key) != 2
            or any(type(x) is not str or not x for x in key)
            or len(groups[key]) != 2
            or any(type(x) is not str or not x for x in groups[key])
            or not isinstance(score, Fraction)
            or not 0 <= score <= 1
        ):
            raise ValueError("invalid candidate identity, group or exact score")
    grouped: dict[Key, list[Key]] = {}
    for key, group in groups.items():
        grouped.setdefault(group, []).append(key)
    if any(len({scores[key] for key in keys}) != 1 for keys in grouped.values()):
        raise ValueError("equality group contains different represented scores")
    winner = min(scores, key=lambda key: (scores[key], key))
    winner_group = groups[winner]
    rivals = [min(keys) for group, keys in grouped.items() if group != winner_group]
    if not rivals:
        return Stability(winner, None, None, None, (), None, None, ())
    competitor = min(rivals, key=lambda key: (scores[key], key))
    radius = (scores[competitor] - scores[winner]) / 2

    def witness(epsilon: Fraction) -> tuple[tuple[Key, Fraction], ...]:
        return tuple(
            sorted(
                (
                    key,
                    min(Fraction(1), score + epsilon)
                    if groups[key] == winner_group
                    else max(Fraction(0), score - epsilon)
                    if groups[key] == groups[competitor]
                    else score,
                )
                for key, score in scores.items()
            )
        )

    tie = witness(radius)
    tie_winner = min(tie, key=lambda item: (item[1], item[0]))[0]
    change_epsilon = (1 + radius) / 2
    changed = witness(change_epsilon)
    change_winner = min(changed, key=lambda item: (item[1], item[0]))[0]
    if change_winner == winner:
        raise ValueError("no distinct selected group can overtake the winner")
    return Stability(
        winner,
        radius,
        competitor,
        tie_winner,
        tie,
        change_epsilon,
        change_winner,
        changed,
    )
