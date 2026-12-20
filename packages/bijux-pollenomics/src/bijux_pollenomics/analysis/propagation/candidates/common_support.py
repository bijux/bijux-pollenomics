"""Common chronology support for represented species-owned sample intervals."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

from bijux_pollenomics.adna.domain.locality import locality_sample_intervals
from bijux_pollenomics.adna.domain.models import AdnaLocalitySummary


@dataclass(frozen=True)
class SampleSupport:
    """An admitted closed interval and its represented source owner."""

    species: str
    source_family: str
    sample_namespace: str
    sample_id: str
    locality_namespace: str
    locality_token: str
    source_releases: tuple[str, ...]
    sample_source_release: str
    younger_bp: int
    older_bp: int


@dataclass(frozen=True)
class CommonSupport:
    """Species roster, admitted supports and exact represented intersections."""

    species: tuple[str, ...]
    supports: tuple[SampleSupport, ...]
    unsupported_species: tuple[str, ...]
    pairwise: tuple[tuple[str, str, tuple[tuple[int, int], ...] | None], ...]
    common: tuple[tuple[int, int], ...] | None


def _intersect(
    left: Sequence[tuple[int, int]], right: Sequence[tuple[int, int]]
) -> tuple[tuple[int, int], ...]:
    """Keep every nonempty intersection in checker input-pair order."""
    return tuple(
        (max(a, c), min(b, d))
        for a, b in left
        for c, d in right
        if max(a, c) <= min(b, d)
    )


def common_chronology_support(
    localities: Sequence[AdnaLocalitySummary],
) -> CommonSupport:
    """Intersect represented species unions without inferring biological dates.

    Missing admitted support is unresolved, not an empty biological range. The
    locality/sample ownership and the source dates remain caller premises.
    """
    species = tuple(sorted({row.species_latin_name for row in localities}))
    if len(species) < 2 or any(not name.strip() for name in species):
        raise ValueError("At least two named represented species are required")
    supports: list[SampleSupport] = []
    owners: set[tuple[str, str, str]] = set()
    for row in localities:
        if not all(
            (
                row.source_family,
                row.sample_namespace,
                row.identity.namespace,
                row.identity.stable_token,
            )
        ):
            raise ValueError("Source, sample and locality identity must be explicit")
        sample_releases = {
            item.sample_id: item.source_release for item in row.sample_chronologies
        }
        for sample_id, interval in locality_sample_intervals(row):
            owner = (row.source_family, row.sample_namespace, sample_id)
            if not sample_id or owner in owners:
                raise ValueError("Sample source identities must be unique")
            owners.add(owner)
            supports.append(
                SampleSupport(
                    row.species_latin_name,
                    *owner,
                    row.identity.namespace,
                    row.identity.stable_token,
                    row.source_releases,
                    sample_releases.get(sample_id, ""),
                    int(interval.younger_bp),
                    int(interval.older_bp),
                )
            )
    supports.sort(
        key=lambda row: (
            row.species,
            row.source_family,
            row.sample_namespace,
            row.sample_id,
            row.locality_namespace,
            row.locality_token,
            row.younger_bp,
            row.older_bp,
        )
    )
    families: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for support in supports:
        families[support.species].append((support.younger_bp, support.older_bp))
    missing = tuple(name for name in species if not families[name])
    pairs = tuple(
        (
            left,
            right,
            _intersect(families[left], families[right])
            if families[left] and families[right]
            else None,
        )
        for left, right in combinations(species, 2)
    )
    common: tuple[tuple[int, int], ...] | None = None
    if not missing:
        common = tuple(families[species[0]])
        for name in species[1:]:
            common = _intersect(common, families[name])
    return CommonSupport(species, tuple(supports), missing, pairs, common)
