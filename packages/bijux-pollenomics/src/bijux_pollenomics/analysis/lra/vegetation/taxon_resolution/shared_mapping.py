"""Paired pollen-direction controls under shared taxon mapping policies."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class LabelCounts:
    """One declared disjoint native label with paired nonnegative counts."""

    label: str
    older: int
    younger: int


@dataclass(frozen=True)
class MappingPolicy:
    """One independently admissible set of indicator labels for both endpoints."""

    identity: str
    labels: tuple[str, ...]


@dataclass(frozen=True)
class MappingContrast:
    """Exact endpoint fractions under one shared mapping policy."""

    policy: str
    older: Fraction
    younger: Fraction

    @property
    def difference(self) -> Fraction:
        """Return younger minus older pollen fraction, not vegetation change."""
        return self.younger - self.older


def paired_contrasts(
    counts: tuple[LabelCounts, ...],
    policies: tuple[MappingPolicy, ...],
    older_total: int,
    younger_total: int,
) -> tuple[MappingContrast, ...]:
    """Evaluate complete caller-supplied policies on the same native counts.

    Native concepts must be disjoint and the two denominators and period
    comparison already qualified; no mapping choice is inferred from spelling.
    """
    if not isinstance(counts, tuple) or not isinstance(policies, tuple):
        raise ValueError("count and policy rosters must be tuples")
    if any(type(n) is not int or n <= 0 for n in (older_total, younger_total)):
        raise ValueError("positive integer pollen denominators are required")
    if not counts or any(not isinstance(c, LabelCounts) for c in counts):
        raise ValueError("a nonempty native count roster is required")
    labels = tuple(c.label for c in counts)
    if (
        any(type(x) is not str or not x or x != x.strip() for x in labels)
        or len(set(labels)) != len(labels)
        or any(
            type(x) is not int or x < 0 for c in counts for x in (c.older, c.younger)
        )
        or sum(c.older for c in counts) > older_total
        or sum(c.younger for c in counts) > younger_total
    ):
        raise ValueError("distinct disjoint counts must fit the declared denominators")
    if not policies or any(not isinstance(p, MappingPolicy) for p in policies):
        raise ValueError("a nonempty explicit policy family is required")
    names: set[str] = set()
    outcomes: list[MappingContrast] = []
    for policy in policies:
        if (
            type(policy.identity) is not str
            or not policy.identity
            or policy.identity != policy.identity.strip()
            or policy.identity in names
            or not isinstance(policy.labels, tuple)
            or any(type(x) is not str or x not in labels for x in policy.labels)
            or len(set(policy.labels)) != len(policy.labels)
        ):
            raise ValueError("unique named policies must select declared labels")
        names.add(policy.identity)
        selected = tuple(c for c in counts if c.label in policy.labels)
        outcomes.append(
            MappingContrast(
                policy.identity,
                Fraction(sum(c.older for c in selected), older_total),
                Fraction(sum(c.younger for c in selected), younger_total),
            )
        )
    return tuple(outcomes)
