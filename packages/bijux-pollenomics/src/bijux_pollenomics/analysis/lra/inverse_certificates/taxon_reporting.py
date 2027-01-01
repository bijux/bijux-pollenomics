"""Finite source reporting and count-dependent missingness controls."""

from fractions import Fraction
from math import comb


def reported_composition(
    latent: tuple[Fraction, ...], reporting: tuple[Fraction, ...]
) -> tuple[Fraction, ...]:
    """Condition independently reported taxon labels on at least one report."""
    if (
        not latent
        or len(latent) != len(reporting)
        or any(
            not isinstance(x, Fraction) or not 0 <= x <= 1
            for x in (*latent, *reporting)
        )
        or sum(latent, Fraction(0)) != 1
    ):
        raise ValueError(
            "closed latent fractions and matching reporting probabilities required"
        )
    weighted = tuple(a * b for a, b in zip(latent, reporting, strict=True))
    total = sum(weighted, Fraction(0))
    if total == 0:
        raise ValueError("no reporting support")
    return tuple(x / total for x in weighted)


def observed_count_law(
    n: int, p: Fraction, report_given_count: tuple[Fraction, ...]
) -> tuple[tuple[Fraction, ...], Fraction]:
    """Return masses for reported counts 0..n and a distinct unreported mass."""
    if (
        type(n) is not int
        or not 0 <= n <= 100
        or not isinstance(p, Fraction)
        or not 0 <= p <= 1
    ):
        raise ValueError("bounded nonnegative total and exact probability required")
    if len(report_given_count) != n + 1 or any(
        not isinstance(q, Fraction) or not 0 <= q <= 1 for q in report_given_count
    ):
        raise ValueError("reporting probabilities must cover every possible count")
    masses = tuple(
        Fraction(comb(n, k)) * p**k * (1 - p) ** (n - k) for k in range(n + 1)
    )
    reported = tuple(m * q for m, q in zip(masses, report_given_count, strict=True))
    return reported, 1 - sum(reported, Fraction(0))


def reporting_svg() -> str:
    """Display exact latent and selectively reported two-taxon compositions."""
    latent = (Fraction(1, 2), Fraction(1, 2))
    observed = reported_composition(latent, (Fraction(1), Fraction(1, 2)))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 100" role="img" '
        'aria-label="Synthetic latent and reported two-taxon proportions">'
        '<text x="10" y="20">Latent A/B</text><text x="10" y="60">Reported A/B</text>'
        f'<rect x="110" y="5" width="{float(latent[0]) * 180:.3f}" height="20" fill="#245f99"/>'
        f'<rect x="110" y="45" width="{float(observed[0]) * 180:.3f}" height="20" fill="#a34129"/>'
        '<text x="110" y="90">Bar length: taxon A proportion</text></svg>'
    )
