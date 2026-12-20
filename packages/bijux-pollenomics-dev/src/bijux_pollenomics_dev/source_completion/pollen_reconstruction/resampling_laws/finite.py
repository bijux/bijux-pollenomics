"""Finite declared clumped-grain, sample-owner and core-block laws."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import comb, lcm
from random import Random


@dataclass(frozen=True)
class Member:
    """One source-qualified sample owner and represented two-taxon counts."""

    owner: str
    counts: tuple[int, int]


@dataclass(frozen=True)
class Core:
    """One declared physical core and all its included sample owners."""

    identity: str
    members: tuple[Member, ...]


@dataclass(frozen=True)
class ClumpedLaw:
    """One owner's declared finite clumped-grain count law."""

    owner: str
    probability: Fraction
    groups: int
    grains_per_group: int
    outcomes: tuple[tuple[int, Fraction], ...]


@dataclass(frozen=True)
class Outcome:
    """One ordered draw and its pooled fraction under the declared law."""

    selected: tuple[str, ...]
    probability: Fraction
    counts: tuple[int, int]
    first_fraction: Fraction


def _identity(value: str) -> bool:
    return type(value) is str and bool(value) and value == value.strip()


def _population(cores: tuple[Core, ...]) -> tuple[Core, ...]:
    if type(cores) is not tuple or not 1 <= len(cores) <= 4:
        raise ValueError("Require one to four declared core blocks")
    if any(type(core) is not Core or not _identity(core.identity) for core in cores):
        raise ValueError("A canonical identity is required for each physical core")
    if len({core.identity for core in cores}) != len(cores):
        raise ValueError("Duplicate physical core identity")
    owners: set[str] = set()
    normalized = []
    for core in sorted(cores, key=lambda item: item.identity):
        if type(core.members) is not tuple or not 1 <= len(core.members) <= 8:
            raise ValueError("Require a bounded nonempty owner roster in each core")
        members = []
        for member in core.members:
            if type(member) is not Member or not _identity(member.owner):
                raise ValueError("A canonical sample owner is required")
            if member.owner in owners:
                raise ValueError("Duplicate sample owner across core blocks")
            if (
                type(member.counts) is not tuple
                or len(member.counts) != 2
                or any(
                    type(count) is not int or count < 0 or count > 100_000
                    for count in member.counts
                )
                or sum(member.counts) == 0
            ):
                raise ValueError("Each owner requires a positive two-taxon count panel")
            owners.add(member.owner)
            members.append(member)
        normalized.append(
            Core(core.identity, tuple(sorted(members, key=lambda item: item.owner)))
        )
    return tuple(normalized)


def _weights(
    ids: tuple[str, ...], weights: tuple[tuple[str, Fraction], ...]
) -> tuple[Fraction, ...]:
    if type(weights) is not tuple or len(weights) != len(ids):
        raise ValueError("Require one probability for each selected source identity")
    if any(type(row) is not tuple or len(row) != 2 for row in weights):
        raise ValueError("Probability rows must pair an identity and fraction")
    if any(
        not _identity(row[0])
        or type(row[1]) is not Fraction
        or row[1] < 0
        or row[1].denominator.bit_length() > 24
        for row in weights
    ):
        raise ValueError("Invalid exact probability")
    mapping = dict(weights)
    if len(mapping) != len(weights) or set(mapping) != set(ids):
        raise ValueError("Probability identities do not match the source roster")
    result = tuple(mapping[identity] for identity in ids)
    if sum(result, Fraction()) != 1:
        raise ValueError("Source probabilities must sum to one")
    return result


def _units(
    cores: tuple[Core, ...], unit: str
) -> tuple[tuple[str, tuple[int, int]], ...]:
    if unit == "sample_owner":
        return tuple(
            sorted(
                (member.owner, member.counts)
                for core in cores
                for member in core.members
            )
        )
    if unit == "physical_core":
        return tuple(
            (
                core.identity,
                (
                    sum(member.counts[0] for member in core.members),
                    sum(member.counts[1] for member in core.members),
                ),
            )
            for core in cores
        )
    raise ValueError("Select sample_owner or physical_core")


def finite_bootstrap(
    cores: tuple[Core, ...],
    *,
    unit: str,
    weights: tuple[tuple[str, Fraction], ...],
    draws: int,
) -> tuple[Outcome, ...]:
    """Enumerate exact ordered pooled-count outcomes from declared iid draws."""
    normalized = _population(cores)
    units = _units(normalized, unit)
    if type(draws) is not int or not 1 <= draws <= 4 or len(units) ** draws > 4096:
        raise ValueError("Draw roster exceeds bounded finite enumeration")
    ids = tuple(identity for identity, _ in units)
    probabilities = _weights(ids, weights)
    result = []
    for indices in product(range(len(units)), repeat=draws):
        probability = Fraction(1)
        counts = [0, 0]
        for index in indices:
            probability *= probabilities[index]
            for taxon in (0, 1):
                counts[taxon] += units[index][1][taxon]
        if probability:
            result.append(
                Outcome(
                    tuple(ids[index] for index in indices),
                    probability,
                    (counts[0], counts[1]),
                    Fraction(counts[0], sum(counts)),
                )
            )
    return tuple(result)


def seeded_draws(
    cores: tuple[Core, ...],
    *,
    unit: str,
    weights: tuple[tuple[str, Fraction], ...],
    draws: int,
    replicates: int,
    seed: int,
) -> tuple[tuple[str, ...], ...]:
    """Generate a finite sample with canonical roster and recorded caller seed."""
    normalized = _population(cores)
    units = _units(normalized, unit)
    if (
        type(draws) is not int
        or not 1 <= draws <= 4
        or type(replicates) is not int
        or not 1 <= replicates <= 1000
        or type(seed) is not int
        or not 0 <= seed < 2**32
    ):
        raise ValueError("Invalid finite draw request")
    ids = tuple(identity for identity, _ in units)
    probabilities = _weights(ids, weights)
    denominator = lcm(*(p.denominator for p in probabilities))
    if denominator.bit_length() > 48:
        raise ValueError("Common probability denominator exceeds resource limit")
    cumulative = []
    total = 0
    for p in probabilities:
        total += int(p * denominator)
        cumulative.append(total)
    rng = Random(seed)
    selections = []
    for _ in range(replicates):
        selected = []
        for _ in range(draws):
            draw = rng.randrange(denominator)
            selected.append(
                ids[
                    next(
                        index for index, upper in enumerate(cumulative) if draw < upper
                    )
                ]
            )
        selections.append(tuple(selected))
    return tuple(selections)


def clumped_counts(
    *, owner: str, probability: Fraction, groups: int, grains_per_group: int
) -> ClumpedLaw:
    """Count one categorical outcome per iid group, repeated for every grain."""
    if (
        not _identity(owner)
        or type(probability) is not Fraction
        or not 0 <= probability <= 1
        or probability.denominator.bit_length() > 24
        or type(groups) is not int
        or not 1 <= groups <= 32
        or type(grains_per_group) is not int
        or not 1 <= grains_per_group <= 32
    ):
        raise ValueError("Invalid declared clump law")
    p = probability
    outcomes = tuple(
        (
            k * grains_per_group,
            Fraction(comb(groups, k)) * p**k * (1 - p) ** (groups - k),
        )
        for k in range(groups + 1)
    )
    return ClumpedLaw(owner, p, groups, grains_per_group, outcomes)
