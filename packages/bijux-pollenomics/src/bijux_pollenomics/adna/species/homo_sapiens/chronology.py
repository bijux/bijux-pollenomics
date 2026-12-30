"""Duplicate-row reconciliation and canonical BP chronology merging."""

from __future__ import annotations

from bijux_pollenomics.adna.domain.models import (
    AdnaChronology,
    AdnaCoordinate,
    AdnaSampleIdentity,
    AdnaSampleRecord,
)
from bijux_pollenomics.core.bp_time import build_bp_interval_label, midpoint_bp_year

from .coordinates import source_location
from .materialization.sample_claims import reconcile_sample_claims
from .text import clean_text


def merge_duplicate_samples(
    existing: AdnaSampleRecord, sample: AdnaSampleRecord
) -> AdnaSampleRecord:
    """Merge duplicate Homo sapiens AADR rows across datasets."""
    if source_location(existing) != source_location(sample):
        raise ValueError("AADR sample has conflicting coordinates")
    if (
        existing.chronology.refusal_reason_code
        and sample.chronology.refusal_reason_code
        and (
            existing.chronology != sample.chronology
            or existing.full_date != sample.full_date
        )
    ):
        raise ValueError("Cannot merge conflicting refused chronologies")
    if existing.chronology.source_date_method != sample.chronology.source_date_method:
        raise ValueError("Cannot merge chronologies with different source date methods")
    master_id, locality, political_entity, locality_identity = reconcile_sample_claims(
        existing, sample
    )
    merged_datasets = tuple(sorted(set(existing.datasets) | set(sample.datasets)))
    refusal_reason = pick_value(
        existing.chronology.refusal_reason_code, sample.chronology.refusal_reason_code
    )
    refused = (
        existing.chronology
        if existing.chronology.refusal_reason_code
        else sample.chronology
        if sample.chronology.refusal_reason_code
        else None
    )
    merged_interval = (
        None if refusal_reason else merge_sample_time_interval(existing, sample)
    )
    return AdnaSampleRecord(
        identity=AdnaSampleIdentity(
            namespace=existing.sample_namespace,
            stable_token=existing.genetic_id,
            accession_lineage=tuple(
                dict.fromkeys(existing.accession_lineage + sample.accession_lineage)
            ),
        ),
        locality_identity=locality_identity,
        species_latin_name=existing.species_latin_name,
        species_common_name=existing.species_common_name,
        source_family=existing.source_family,
        source_release=existing.source_release,
        record_modality=existing.record_modality,
        review_strength=existing.review_strength,
        provenance_quality=existing.provenance_quality,
        master_id=master_id,
        group_id=pick_value(existing.group_id, sample.group_id),
        locality=locality,
        political_entity=political_entity,
        coordinates=AdnaCoordinate(
            latitude=existing.latitude,
            longitude=existing.longitude,
            latitude_text=pick_value(existing.latitude_text, sample.latitude_text),
            longitude_text=pick_value(existing.longitude_text, sample.longitude_text),
            confidence=pick_value(
                existing.coordinate_confidence, sample.coordinate_confidence
            )
            or "unknown",
        ),
        publication=pick_value(existing.publication, sample.publication),
        year_first_published=pick_value(
            existing.year_first_published, sample.year_first_published
        ),
        full_date=(
            existing.full_date
            if existing.chronology.refusal_reason_code
            else sample.full_date
            if sample.chronology.refusal_reason_code
            else pick_value(existing.full_date, sample.full_date)
        ),
        chronology=AdnaChronology(
            original_text=(
                refused.original_text
                if refused is not None
                else pick_time_label(existing, sample, merged_interval)
            ),
            time_start_bp=merged_interval[0] if merged_interval is not None else None,
            time_end_bp=merged_interval[1] if merged_interval is not None else None,
            time_mean_bp=(
                None
                if refusal_reason
                else mean_bp_from_samples(existing, sample, merged_interval)
            ),
            date_stddev_bp=(
                refused.date_stddev_bp
                if refused is not None
                else pick_value(existing.date_stddev_bp, sample.date_stddev_bp)
            ),
            source_mean_bp_text=(
                refused.source_mean_bp_text
                if refused is not None
                else pick_value(
                    existing.chronology.source_mean_bp_text,
                    sample.chronology.source_mean_bp_text,
                )
            ),
            dating_basis=(
                refused.dating_basis
                if refused is not None
                else pick_value(existing.dating_basis, sample.dating_basis) or "unknown"
            ),
            evidence_class=(
                refused.evidence_class
                if refused is not None
                else pick_value(
                    existing.chronology.evidence_class, sample.chronology.evidence_class
                )
            ),
            precision_posture=(
                refused.precision_posture
                if refused is not None
                else pick_value(
                    existing.chronology.precision_posture,
                    sample.chronology.precision_posture,
                )
            ),
            refusal_reason_code=refusal_reason,
            source_date_method=existing.chronology.source_date_method,
        ),
        data_type=pick_value(existing.data_type, sample.data_type),
        molecular_sex=pick_value(existing.molecular_sex, sample.molecular_sex),
        datasets=merged_datasets,
    )


def merge_sample_time_interval(
    left: AdnaSampleRecord, right: AdnaSampleRecord
) -> tuple[int, int] | None:
    """Merge two sample intervals into one canonical younger/older BP span."""
    intervals = [
        interval
        for interval in (
            (left.time_start_bp, left.time_end_bp)
            if left.time_start_bp is not None and left.time_end_bp is not None
            else None,
            (right.time_start_bp, right.time_end_bp)
            if right.time_start_bp is not None and right.time_end_bp is not None
            else None,
        )
        if interval is not None
    ]
    if not intervals:
        return None
    return (min(start for start, _ in intervals), max(end for _, end in intervals))


def pick_value(left: str, right: str) -> str:
    """Prefer the first populated release value."""
    return left or right


def mean_bp_from_samples(
    left: AdnaSampleRecord,
    right: AdnaSampleRecord,
    merged_interval: tuple[int, int] | None,
) -> int | None:
    """Preserve source means, deriving a midpoint only for a populated span."""
    for value in (left.time_mean_bp, right.time_mean_bp):
        if value is not None:
            return value
    if merged_interval is None:
        return None
    return midpoint_bp_year(merged_interval[0], merged_interval[1])


def pick_time_label(
    left: AdnaSampleRecord,
    right: AdnaSampleRecord,
    merged_interval: tuple[int, int] | None,
) -> str:
    """Preserve the strongest source label before deriving a BP interval label."""
    for value in (left.time_label, right.time_label, left.full_date, right.full_date):
        if clean_text(value):
            return clean_text(value)
    if merged_interval is None:
        return ""
    return build_bp_interval_label(merged_interval[0], merged_interval[1])


_pick_value = pick_value
_mean_bp_from_samples = mean_bp_from_samples
_pick_time_label = pick_time_label
