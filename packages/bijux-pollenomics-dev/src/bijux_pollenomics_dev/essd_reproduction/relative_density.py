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


def normalized_strength_limit(
    local_baseline: Sequence[Fraction], background: Sequence[Fraction]
) -> Fraction | None:
    """Return the sharp nonnegative strength limit, or None when unbounded.

    Both compositions share a caller-declared taxon axis. The local
    composition at strength t is q + t(q - h). This is an exact conditional
    calculation; it does not determine a physical strength.
    """
    if not local_baseline or len(local_baseline) != len(background):
        raise ValueError("Compositions must have the same nonempty taxon axis")
    if any(type(x) is not Fraction for x in (*local_baseline, *background)):
        raise TypeError("Compositions must contain exact Fraction values")
    if any(x < 0 for x in (*local_baseline, *background)) or (
        sum(local_baseline) != 1 or sum(background) != 1
    ):
        raise ValueError("Compositions must be nonnegative and closed")
    bounds = [
        q / (h - q) for q, h in zip(local_baseline, background, strict=True) if h > q
    ]
    return min(bounds) if bounds else None


def density_cover_bounds(
    pollen: Sequence[Fraction],
    local_response: Sequence[Fraction],
    regional: Sequence[Fraction],
    max_density: Fraction,
) -> tuple[Fraction | None, tuple[tuple[Fraction, Fraction], ...]]:
    """Give the feasible density limit and sharp cover bounds on [0, max_density].

    The supplied interval must be feasible. The limit is None when the family
    is unbounded, including zero regional deposition. Exact endpoints suffice
    because each component is affine in density.
    """
    baseline = compatible_cover(pollen, local_response, regional, Fraction(0))
    endpoint = compatible_cover(pollen, local_response, regional, max_density)
    scaled_regional = tuple(
        r / a for r, a in zip(regional, local_response, strict=True)
    )
    regional_mass = sum(scaled_regional, Fraction(0))
    if regional_mass:
        background = tuple(x / regional_mass for x in scaled_regional)
        limit = normalized_strength_limit(baseline, background)
        density_limit = None if limit is None else limit / regional_mass
    else:
        density_limit = None
    return density_limit, tuple(
        (min(a, b), max(a, b)) for a, b in zip(baseline, endpoint, strict=True)
    )
