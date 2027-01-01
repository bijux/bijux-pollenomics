"""Conservative exact-index quantile controls under a declared IID law."""

from dataclasses import dataclass
from fractions import Fraction
from math import ceil, comb


@dataclass(frozen=True)
class DrawEvidence:
    """Provenance and sampling-law qualification supplied by the caller."""

    source: str
    attempted: int
    retained: tuple[Fraction, ...]
    iid_evidence: str | None
    selection_evidence: str | None


def failure_bound(n: int, epsilon: Fraction) -> Fraction:
    """An exact rational upper bound for the two-sided DKW failure chance."""
    if (
        type(n) is not int
        or n <= 0
        or type(epsilon) is not Fraction
        or not 0 < epsilon <= 1
    ):
        raise ValueError("positive draw count and exact unit epsilon required")
    return min(Fraction(1), Fraction(2) / (1 + 2 * n * epsilon**2))


def bernoulli_cdf_failure(
    n: int, zero_probability: Fraction, epsilon: Fraction
) -> Fraction:
    """Enumerate P(sup|F_n-F| > epsilon) for IID binary draws exactly."""
    if (
        type(n) is not int
        or not 1 <= n <= 200
        or type(zero_probability) is not Fraction
        or not 0 <= zero_probability <= 1
        or type(epsilon) is not Fraction
        or not 0 < epsilon <= 1
    ):
        raise ValueError("finite count, unit probability and positive epsilon required")
    return sum(
        (
            Fraction(comb(n, k))
            * zero_probability**k
            * (1 - zero_probability) ** (n - k)
            for k in range(n + 1)
            if abs(Fraction(k, n) - zero_probability) > epsilon
        ),
        Fraction(),
    )


def required_draws(epsilon: Fraction, alpha: Fraction) -> int:
    """Return a sufficient integer n for the conservative rational bound."""
    if (
        type(epsilon) is not Fraction
        or not 0 < epsilon <= 1
        or type(alpha) is not Fraction
        or not 0 < alpha < 1
    ):
        raise ValueError("epsilon and failure probability must be in (0,1]")
    return max(1, ceil((Fraction(2) / alpha - 1) / (2 * epsilon**2)))


def quantile_bounds(
    evidence: DrawEvidence, probability: Fraction, epsilon: Fraction, alpha: Fraction
) -> tuple[Fraction, Fraction] | None:
    """Return order-statistic bounds, or None when the sampling law is unqualified.

    The represented quantile is inf{x : F(x) >= probability} on [0,1]. A
    nonempty IID evidence description is a caller-supplied premise, not an
    inference from a seed or this function's validation. Selection needs its
    own justification whenever any attempts are omitted.
    """
    if (
        not isinstance(evidence, DrawEvidence)
        or not isinstance(evidence.source, str)
        or not evidence.source.strip()
        or type(evidence.attempted) is not int
        or not isinstance(evidence.retained, tuple)
        or evidence.attempted < len(evidence.retained)
        or not evidence.retained
    ):
        raise ValueError(
            "source and consistent nonempty attempted/retained counts required"
        )
    if any(type(x) is not Fraction or not 0 <= x <= 1 for x in evidence.retained):
        raise ValueError("draws must be exact unit fractions")
    if (
        type(probability) is not Fraction
        or not 0 < probability < 1
        or type(alpha) is not Fraction
        or not 0 < alpha < 1
    ):
        raise ValueError("quantile level and failure probability must lie in (0,1)")
    n = len(evidence.retained)
    if failure_bound(n, epsilon) > alpha:
        return None
    if not isinstance(evidence.iid_evidence, str) or not evidence.iid_evidence.strip():
        return None
    if evidence.attempted != n and (
        not isinstance(evidence.selection_evidence, str)
        or not evidence.selection_evidence.strip()
    ):
        return None
    ordered = sorted(evidence.retained)
    lower_level, upper_level = probability - epsilon, probability + epsilon
    lower = Fraction(0) if lower_level <= 0 else ordered[ceil(n * lower_level) - 1]
    upper = Fraction(1) if upper_level > 1 else ordered[ceil(n * upper_level) - 1]
    return lower, upper


def joint_failure(
    bounds: tuple[Fraction | None, ...], alpha: Fraction
) -> Fraction | None:
    """Combine qualified per-taxon bounds without assuming taxon independence."""
    if not bounds or type(alpha) is not Fraction or not 0 < alpha < 1:
        raise ValueError("a nonempty family and a failure budget in (0,1) are required")
    if any(bound is None for bound in bounds):
        return None
    complete = tuple(bound for bound in bounds if bound is not None)
    if any(type(bound) is not Fraction or not 0 <= bound <= 1 for bound in complete):
        raise ValueError("failure bounds must be exact probabilities")
    total = sum(complete, Fraction())
    return total if total <= alpha else None
