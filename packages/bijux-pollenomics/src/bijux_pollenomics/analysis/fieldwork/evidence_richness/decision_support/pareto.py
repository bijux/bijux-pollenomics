"""Compare fully observed evidence vectors without choosing a global utility.

The inputs are exact rational values in declared units. Missing attributes are
not ecological zeros and make a pair incomparable by this procedure.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

Direction = Literal["higher", "lower"]
Relation = Literal["dominates", "dominated", "tied", "incomparable", "unknown"]


@dataclass(frozen=True)
class Attribute:
    """One numerical quality axis; ordinal values need a separate model."""

    name: str
    unit: str
    direction: Direction

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.unit.strip():
            raise ValueError("attribute name and unit must be nonempty")
        if self.direction not in ("higher", "lower"):
            raise ValueError("attribute direction must be higher or lower")


@dataclass(frozen=True)
class Candidate:
    """Source identity and values aligned to a declared attribute roster."""

    source_id: str
    values: tuple[Fraction | None, ...]

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("candidate source identity must be nonempty")
        if any(
            value is not None and type(value) is not Fraction for value in self.values
        ):
            raise ValueError("values must be exact fractions or explicitly missing")


def _validate(attributes: tuple[Attribute, ...], candidate: Candidate) -> None:
    if not attributes or len({attribute.name for attribute in attributes}) != len(
        attributes
    ):
        raise ValueError("attribute roster must be nonempty and uniquely named")
    if len(candidate.values) != len(attributes):
        raise ValueError("candidate values must match the attribute roster")


def compare(
    attributes: tuple[Attribute, ...], left: Candidate, right: Candidate
) -> Relation:
    """Compare a pair in a common complete numerical observation domain."""
    _validate(attributes, left)
    _validate(attributes, right)
    if any(value is None for value in (*left.values, *right.values)):
        return "unknown"
    signs: list[int] = []
    for attribute, a, b in zip(attributes, left.values, right.values, strict=True):
        assert a is not None and b is not None
        delta = a - b if attribute.direction == "higher" else b - a
        signs.append((delta > 0) - (delta < 0))
    if all(sign == 0 for sign in signs):
        return "tied"
    if all(sign >= 0 for sign in signs):
        return "dominates"
    if all(sign <= 0 for sign in signs):
        return "dominated"
    return "incomparable"


def utility(
    attributes: tuple[Attribute, ...],
    candidate: Candidate,
    weights: tuple[Fraction, ...],
) -> Fraction:
    """Evaluate an explicitly chosen strictly positive linear utility scenario.

    Weights must carry the appropriate inverse units; callers own their scientific
    interpretation. An unknown input cannot be used to compute a score.
    """
    _validate(attributes, candidate)
    if len(weights) != len(attributes) or any(
        type(weight) is not Fraction or weight <= 0 for weight in weights
    ):
        raise ValueError("one strictly positive exact weight is required per axis")
    if any(value is None for value in candidate.values):
        raise ValueError("utility is unavailable for missing evidence")
    total = Fraction(0)
    for attribute, value, weight in zip(
        attributes, candidate.values, weights, strict=True
    ):
        assert value is not None
        total += weight * (value if attribute.direction == "higher" else -value)
    return total


def comparisons(
    attributes: tuple[Attribute, ...], candidates: tuple[Candidate, ...]
) -> dict[str, dict[str, Relation]]:
    """Return a pairwise table without converting unknown pairs into a frontier."""
    if len({candidate.source_id for candidate in candidates}) != len(candidates):
        raise ValueError("candidate source identities must be unique")
    for candidate in candidates:
        _validate(attributes, candidate)
    if not candidates:
        raise ValueError("candidate roster must be nonempty")
    return {
        left.source_id: {
            right.source_id: compare(attributes, left, right) for right in candidates
        }
        for left in candidates
    }
