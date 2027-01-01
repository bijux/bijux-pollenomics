"""Exact finite posterior and group-invariance checks."""

from fractions import Fraction


def posterior(
    prior: tuple[Fraction, ...], likelihood: tuple[Fraction, ...]
) -> tuple[Fraction, ...]:
    """Normalize a proper finite prior and a nonnegative likelihood."""
    if (
        not prior
        or len(prior) != len(likelihood)
        or any(type(x) is not Fraction or x < 0 for x in (*prior, *likelihood))
        or sum(prior, Fraction()) != 1
    ):
        raise ValueError(
            "proper prior and aligned nonnegative exact likelihood required"
        )
    weighted = tuple(p * ell for p, ell in zip(prior, likelihood, strict=True))
    evidence = sum(weighted, Fraction())
    if not evidence:
        raise ValueError("posterior requires positive evidence")
    return tuple(x / evidence for x in weighted)


def group_invariant(
    values: tuple[Fraction, ...], permutations: tuple[tuple[int, ...], ...]
) -> bool:
    """Check invariance under a finite permutation group, validating closure."""
    n = len(values)
    if not n or any(type(x) is not Fraction for x in values) or not permutations:
        raise ValueError("exact values and a finite permutation group are required")
    identity = tuple(range(n))
    if any(
        not isinstance(p, tuple)
        or len(p) != n
        or any(type(i) is not int for i in p)
        or set(p) != set(identity)
        for p in permutations
    ):
        raise ValueError("each group element must be a permutation")
    group = set(permutations)
    if len(group) != len(permutations) or identity not in group:
        raise ValueError("group must contain one identity and distinct elements")
    if any(tuple(p[q[i]] for i in identity) not in group for p in group for q in group):
        raise ValueError("group must be closed under composition")
    return all(values[i] == values[p[i]] for p in group for i in identity)
