"""Exact conditional cover family for a homogeneous pollen forward model."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction


def compatible_cover(
    pollen: Sequence[Fraction],
    local_response: Sequence[Fraction],
    regional: Sequence[Fraction],
    density: Fraction,
) -> tuple[Fraction, ...]:
    """Solve closed pollen = closure(response * cover + density * regional).

    Values are exact rationals in a common, ordered taxon axis. Regional is
    already productivity weighted; density scales its deposition relative to
    the local response. Infeasible density values are refused.
    """
    if not pollen or len(pollen) != len(local_response) or len(pollen) != len(regional):
        raise ValueError("Taxon axes must be nonempty and have equal lengths")
    if any(
        type(x) is not Fraction for x in (*pollen, *local_response, *regional, density)
    ):
        raise TypeError("Inputs must be exact Fraction values")
    if any(x < 0 for x in pollen) or sum(pollen) != 1:
        raise ValueError("Pollen must be a nonnegative closed composition")
    if any(x <= 0 for x in local_response):
        raise ValueError("Local response must be positive")
    if any(x < 0 for x in regional) or density < 0:
        raise ValueError("Regional deposition and density must be nonnegative")
    mass = (
        1 + density * sum(r / a for r, a in zip(regional, local_response, strict=True))
    ) / sum(p / a for p, a in zip(pollen, local_response, strict=True))
    cover = tuple(
        (mass * p - density * r) / a
        for p, a, r in zip(pollen, local_response, regional, strict=True)
    )
    if any(x < 0 for x in cover):
        raise ValueError("Density is infeasible for the declared pollen and response")
    return cover
