"""Exact finite uncertainty decomposition with explicit refused outcomes."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Draw:
    """One named joint draw, its probability, admission and optional outcome."""

    identity: str
    probability: Fraction
    accepted: bool
    value: Fraction | None


@dataclass(frozen=True)
class Decomposition:
    """Conditional statistics and optional unconditional variance terms."""

    accepted_mass: Fraction
    accepted_mean: Fraction | None
    refused_mean: Fraction | None
    total_mean: Fraction | None
    total_variance: Fraction | None
    within_variance: Fraction | None
    between_variance: Fraction | None
    hypothetical_mean_bounds: tuple[Fraction, Fraction] | None


def decompose(
    draws: tuple[Draw, ...],
    hypothetical_domain: tuple[Fraction, Fraction] | None = None,
) -> Decomposition:
    """Decompose a fully specified law, or bound only explicitly missing outcomes.

    No value is assigned to a missing refused outcome unless a separate domain
    is supplied, in which case it yields only hypothetical outer mean bounds.
    """
    if (
        not isinstance(draws, tuple)
        or not draws
        or any(not isinstance(d, Draw) for d in draws)
        or any(
            type(d.identity) is not str
            or not d.identity
            or d.identity != d.identity.strip()
            for d in draws
        )
        or len({d.identity for d in draws}) != len(draws)
        or any(
            type(d.probability) is not Fraction
            or d.probability <= 0
            or type(d.accepted) is not bool
            or (d.value is not None and type(d.value) is not Fraction)
            or (d.accepted and d.value is None)
            for d in draws
        )
        or sum((d.probability for d in draws), Fraction()) != 1
    ):
        raise ValueError(
            "unique draws with positive normalized probabilities and accepted values are required"
        )
    if hypothetical_domain is not None:
        if (
            not isinstance(hypothetical_domain, tuple)
            or len(hypothetical_domain) != 2
            or any(type(v) is not Fraction for v in hypothetical_domain)
            or hypothetical_domain[0] > hypothetical_domain[1]
        ):
            raise ValueError("an ordered exact hypothetical outcome domain is required")
        lo, hi = hypothetical_domain
        if any(d.value is not None and not lo <= d.value <= hi for d in draws):
            raise ValueError("known outcomes must lie in the supplied domain")
    groups = tuple(
        tuple(d for d in draws if d.accepted == flag) for flag in (True, False)
    )
    masses = tuple(sum((d.probability for d in group), Fraction()) for group in groups)

    def conditional_mean(group: tuple[Draw, ...], mass: Fraction) -> Fraction | None:
        if not mass or any(d.value is None for d in group):
            return None
        return (
            sum(
                (d.probability * d.value for d in group if d.value is not None),
                Fraction(),
            )
            / mass
        )

    means = tuple(
        conditional_mean(group, mass)
        for group, mass in zip(groups, masses, strict=True)
    )
    missing = tuple(d for d in draws if d.value is None)
    if missing:
        bounds = None
        if hypothetical_domain is not None:
            known = sum(
                (d.probability * d.value for d in draws if d.value is not None),
                Fraction(),
            )
            missing_mass = sum((d.probability for d in missing), Fraction())
            bounds = (
                known + missing_mass * hypothetical_domain[0],
                known + missing_mass * hypothetical_domain[1],
            )
        return Decomposition(
            masses[0], means[0], means[1], None, None, None, None, bounds
        )
    mean = sum(
        (d.probability * d.value for d in draws if d.value is not None), Fraction()
    )
    variance = sum(
        (d.probability * (d.value - mean) ** 2 for d in draws if d.value is not None),
        Fraction(),
    )
    within = sum(
        (
            d.probability * (d.value - group_mean) ** 2
            for group, group_mean in zip(groups, means, strict=True)
            if group_mean is not None
            for d in group
            if d.value is not None
        ),
        Fraction(),
    )
    between = sum(
        (
            mass * (group_mean - mean) ** 2
            for mass, group_mean in zip(masses, means, strict=True)
            if group_mean is not None
        ),
        Fraction(),
    )
    return Decomposition(
        masses[0], means[0], means[1], mean, variance, within, between, (mean, mean)
    )
