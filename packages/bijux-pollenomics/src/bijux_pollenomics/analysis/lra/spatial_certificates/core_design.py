"""Finite core placement under declared focusing-bias scenarios."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class CoreCandidate:
    """One candidate's paired bias and variance across common scenarios."""

    identity: str
    bias: tuple[Fraction, ...]
    variance: tuple[Fraction, ...]


def minimax_cores(
    candidates: tuple[CoreCandidate, ...],
) -> tuple[Fraction, tuple[str, ...]]:
    """Enumerate the global finite minimum of worst-case bias² + variance."""
    if not candidates or len({x.identity for x in candidates}) != len(candidates):
        raise ValueError("A nonempty set of distinct core identities is required")
    width = len(candidates[0].bias)
    if not width or any(
        not x.identity or len(x.bias) != width or len(x.variance) != width
        for x in candidates
    ):
        raise ValueError("All cores require the same nonempty scenario axis")
    if any(
        not isinstance(v, Fraction) for x in candidates for v in (*x.bias, *x.variance)
    ) or any(v < 0 for x in candidates for v in x.variance):
        raise ValueError("Bias and nonnegative variance require exact fractions")
    risks = tuple(
        max(b * b + v for b, v in zip(x.bias, x.variance, strict=True))
        for x in candidates
    )
    optimum = min(risks)
    return optimum, tuple(
        x.identity for x, risk in zip(candidates, risks, strict=True) if risk == optimum
    )
