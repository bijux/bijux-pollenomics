"""Query application and release-bundle boundaries for Homo sapiens records."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from decimal import Decimal

from bijux_pollenomics.adna.domain.models import AdnaSampleRecord
from bijux_pollenomics.adna.workflow.runtime import (
    AdnaSampleQuery,
    AdnaSourceBundle,
    AdnaSpeciesRuntimeManifest,
)

from .chronology import merge_duplicate_samples
from .coordinates import source_location
from .release import ReleaseCacheKey


@dataclass(frozen=True)
class CountryRecords:
    """Immutable cached samples and dataset counts for one country."""

    samples: tuple[AdnaSampleRecord, ...]
    dataset_counts: tuple[tuple[str, int], ...]
    conflicting_ids: tuple[str, ...] = ()
    reconciliation_error: str | None = None


EMPTY_COUNTRY_RECORDS = CountryRecords(samples=(), dataset_counts=())

ReleaseLoader = Callable[[ReleaseCacheKey], tuple[AdnaSampleRecord, ...]]
CountryLoader = Callable[[ReleaseCacheKey], dict[str, CountryRecords]]
SampleMatcher = Callable[[AdnaSampleRecord, AdnaSampleQuery], bool]


def load_homo_sapiens_samples(
    *,
    manifest: AdnaSpeciesRuntimeManifest,
    query: AdnaSampleQuery | None,
    cache_key: ReleaseCacheKey,
    release_loader: ReleaseLoader,
    country_loader: CountryLoader,
    sample_matcher: SampleMatcher,
) -> tuple[list[AdnaSampleRecord], Counter[str]]:
    """Filter source rows, reconcile their samples, and count matching source rows.

    Non-time filters define the source population for chronology. Coordinate
    conflicts for a selected genetic ID are checked across the entire captured
    release, including datasets or countries excluded by the query. Source
    decimal text is compared exactly; missing text uses the represented binary64
    value and cannot recover source precision. For time queries, any refused
    date in the selected population holds that sample. Duplicate chronology
    reconciliation errors apply to the selected population, including when a
    country-only result is served from the release cache.
    """
    if manifest.species.latin_name != "Homo sapiens":
        raise ValueError(
            "Homo sapiens AADR loader cannot be used for species "
            f"{manifest.species.latin_name}"
        )
    normalized_query = query.normalized() if query is not None else AdnaSampleQuery()
    if is_country_only_query(normalized_query):
        political_entity = normalized_query.political_entity
        if political_entity is None:
            raise ValueError("Country-only AADR queries require a political entity")
        cached_records = country_loader(cache_key).get(
            political_entity.casefold(), EMPTY_COUNTRY_RECORDS
        )
        if cached_records.conflicting_ids:
            raise ValueError("AADR selected sample has conflicting coordinates")
        if cached_records.reconciliation_error is not None:
            raise ValueError(cached_records.reconciliation_error)
        return list(cached_records.samples), Counter(
            dict(cached_records.dataset_counts)
        )

    combined: dict[str, AdnaSampleRecord] = {}
    dataset_counts: Counter[str] = Counter()
    has_time_filter = (
        normalized_query.time_start_bp is not None
        or normalized_query.time_end_bp is not None
    )
    selection_query = (
        replace(normalized_query, time_start_bp=None, time_end_bp=None)
        if has_time_filter
        else normalized_query
    )
    matched_counts: dict[str, Counter[str]] = {}
    refused_ids: set[str] = set()
    release = release_loader(cache_key)
    conflicting_ids = conflicting_location_ids(release)
    for sample in release:
        if not sample_matcher(sample, selection_query):
            continue
        if sample.genetic_id in conflicting_ids:
            raise ValueError("AADR selected sample has conflicting coordinates")
        if has_time_filter and sample.chronology.refusal_reason_code:
            refused_ids.add(sample.genetic_id)
        if not sample_matcher(sample, normalized_query):
            continue
        matched_counts.setdefault(sample.genetic_id, Counter()).update(sample.datasets)
        existing = combined.get(sample.genetic_id)
        combined[sample.genetic_id] = (
            sample if existing is None else merge_duplicate_samples(existing, sample)
        )
    samples = []
    for sample in combined.values():
        counts = matched_counts.get(sample.genetic_id)
        if counts is not None and sample.genetic_id not in refused_ids:
            samples.append(sample)
            dataset_counts.update(counts)
    samples.sort(key=sample_sort_key)
    return samples, dataset_counts


def conflicting_location_ids(samples: tuple[AdnaSampleRecord, ...]) -> set[str]:
    """Detect different exact source coordinates for each release-level identity."""
    locations: dict[str, tuple[Decimal | None, Decimal | None]] = {}
    conflicts: set[str] = set()
    for sample in samples:
        try:
            location = source_location(sample)
        except ValueError:
            conflicts.add(sample.genetic_id)
            continue
        previous = locations.setdefault(sample.genetic_id, location)
        if previous != location:
            conflicts.add(sample.genetic_id)
    return conflicts


def single_human_bundle(manifest: AdnaSpeciesRuntimeManifest) -> AdnaSourceBundle:
    """Require exactly one AADR source bundle for the human runtime."""
    if len(manifest.source_bundles) != 1:
        raise ValueError(
            "Homo sapiens runtime manifest must expose exactly one source bundle"
        )
    return manifest.source_bundles[0]


def is_country_only_query(query: AdnaSampleQuery) -> bool:
    """Identify the cacheable country-only query surface."""
    return bool(query.political_entity) and not any(
        (
            query.locality_token,
            query.dataset_names,
            query.modalities,
            query.provenance_qualities,
            query.review_strengths,
            query.time_start_bp is not None,
            query.time_end_bp is not None,
        )
    )


def sample_sort_key(sample: AdnaSampleRecord) -> tuple[str, str, str]:
    """Return the stable public ordering key for normalized samples."""
    return (
        (sample.locality or "").casefold(),
        sample.master_id.casefold(),
        sample.genetic_id.casefold(),
    )
