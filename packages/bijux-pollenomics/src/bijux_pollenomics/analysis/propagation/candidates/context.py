"""Locality evidence context supplied to candidate ranking."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ....collection.contracts.cardinality import require_nonnegative_count

if TYPE_CHECKING:
    from ....reporting.models import LocalitySummary


@dataclass(frozen=True)
class CandidateSiteContext:
    """One rankable locality anchor plus direct and contextual evidence around it."""

    locality: LocalitySummary
    direct_evidence: tuple[LocalitySummary, ...] = field(default_factory=tuple)
    nearby_context_points: int = 0
    nearby_context_layer_count: int = 0
    time_aware_context_points: int = 0
    temporal_overlap_points: int = 0
    nearest_context_distance_km: float | None = None

    def __post_init__(self) -> None:
        distinct: list[LocalitySummary] = []
        owners: set[tuple[str, str, str, str]] = set()
        for evidence in self.direct_evidence or (self.locality,):
            if evidence in distinct:
                continue
            keys = _sample_owner_keys(evidence)
            if owners.intersection(keys):
                raise ValueError(
                    "Overlapping source-owned samples in conflicting locality summaries"
                )
            owners.update(keys)
            distinct.append(evidence)
        object.__setattr__(self, "direct_evidence", tuple(distinct))

    @property
    def direct_sample_count(self) -> int:
        return sum(locality.sample_count for locality in self.direct_evidence)

    @property
    def distinct_species_count(self) -> int:
        return len({locality.species_latin_name for locality in self.direct_evidence})

    @property
    def record_modalities(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    modality
                    for locality in self.direct_evidence
                    for modality in locality.record_modalities
                }
            )
        )

    @property
    def review_strengths(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    strength
                    for locality in self.direct_evidence
                    for strength in locality.review_strengths
                }
            )
        )

    @property
    def provenance_qualities(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    quality
                    for locality in self.direct_evidence
                    for quality in locality.provenance_qualities
                }
            )
        )


def _sample_owner_keys(locality: LocalitySummary) -> set[tuple[str, str, str, str]]:
    count = require_nonnegative_count(
        locality.sample_count, field="locality sample count"
    )
    samples = locality.sample_ids
    if (
        len(samples) != count
        or len(set(samples)) != count
        or any(not sample.strip() or sample != sample.strip() for sample in samples)
    ):
        raise ValueError(
            "Locality sample count requires distinct source-owned sample IDs"
        )
    if not samples:
        return set()
    releases = set(locality.source_releases)
    if (
        not locality.sample_namespace.strip()
        or not locality.source_family.strip()
        or not releases
        or any(not release.strip() for release in releases)
    ):
        raise ValueError(
            "Locality ranking requires a source-owned sample namespace and release"
        )
    if len(releases) == 1:
        release = next(iter(releases))
        return {
            (locality.source_family, locality.sample_namespace, release, sample)
            for sample in samples
        }

    owners_by_sample = {
        support.sample_id: support.source_release
        for support in locality.sample_chronologies
    }
    if (
        len(owners_by_sample) != len(locality.sample_chronologies)
        or owners_by_sample.keys() != set(samples)
        or not set(owners_by_sample.values()).issubset(releases)
    ):
        raise ValueError(
            "Mixed-release locality ranking requires a release for every source-owned sample"
        )
    return {
        (locality.source_family, locality.sample_namespace, release, sample)
        for sample, release in owners_by_sample.items()
    }
