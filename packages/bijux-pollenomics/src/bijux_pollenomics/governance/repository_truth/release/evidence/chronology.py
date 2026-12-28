"""Assess chronological and historical extraction evidence for release diagnostics."""

from __future__ import annotations

from collections import Counter

from bijux_pollenomics.adna.projects.evidence.chronology import (
    ADNA_CHRONOLOGY_EVIDENCE_CLASSES,
    ADNA_CHRONOLOGY_NORMALIZATION_STATUSES,
)
from bijux_pollenomics.core import TEMPORAL_COMPARABILITY_POSTURES

from .records import (
    EvidenceFiles,
    EvidenceOutcome,
    _count,
    _fields,
    _invalid,
    _keyed_rows,
    _missing,
    _outcome,
    _reconcile_category_rows,
    _reconcile_counts,
    _review_rows,
    _strings,
)

_SEAD_POSTURES = frozenset(TEMPORAL_COMPARABILITY_POSTURES) - {"refused"}
_SAMPLE_REVIEW = "animal_sample_database_review.json"


def assess_extraction(evidence: EvidenceFiles) -> EvidenceOutcome:
    """Assess the typed extraction disposition with its population and blockers."""
    try:
        review = evidence.document(_SAMPLE_REVIEW, "animal-sample-database-review.v1")
        declared = review.get("region_agnostic_contract_ready")
        blockers = _strings(review.get("blockers"))
        counts = _fields(review.get("counts"))
        samples = _count(counts.get("sample_row_count"))
        mapped = _count(counts.get("mapped_sample_count"))
        papers = _count(counts.get("tracked_paper_count"))
        archived = _count(counts.get("papers_with_archived_supplements"))
        if not isinstance(declared, bool) or mapped > samples or archived > papers:
            raise ValueError("Animal extraction readiness or counts are inconsistent")
        if declared and not _has_region_agnostic_population(review, counts, blockers):
            raise ValueError(
                "Positive extraction readiness lacks a qualified population"
            )
    except FileNotFoundError as exc:
        return _missing(exc)
    except ValueError as exc:
        return _invalid(exc)
    if not samples:
        return EvidenceOutcome("unavailable", "The extraction review has no samples.")
    return _outcome(
        declared,
        "The animal extraction review supports the region-agnostic contract.",
        "The animal extraction review still refuses the region-agnostic contract.",
    )


def assess_sead(evidence: EvidenceFiles, sources: EvidenceFiles) -> EvidenceOutcome:
    """Reconcile SEAD review counts to the current row-owning temporal source."""
    published_counts: dict[str, int] | None = None
    try:
        published = evidence.document(
            "repository_sead_legibility_review.json",
            "repository-sead-legibility-review.v1",
        )
        rows = _count(published.get("row_count"))
        published_counts = _reconcile_counts(
            published.get("comparability_posture_counts"), rows
        )
        if (
            published.get("source_family") != "sead"
            or published_counts.keys() - _SEAD_POSTURES
        ):
            raise ValueError("SEAD review uses an unsupported source family or posture")
        for key in ("access_visibility_counts", "normalization_risk_counts"):
            _reconcile_counts(published.get(key), rows)
    except FileNotFoundError:
        # A new assembly can validate the current source before writing its summary.
        pass
    except ValueError as exc:
        return _invalid(exc)
    try:
        native = sources.document(
            "sead/review/temporal_review.json", "sead-temporal-review.v2"
        )
        population = _keyed_rows(native.get("rows"), "site_uuid")
        native_counts = _reconcile_counts(
            native.get("comparability_posture_counts"), len(population)
        )
        actual = Counter(
            posture
            for row in population.values()
            if isinstance(posture := row.get("comparability_posture"), str)
        )
        if (
            native_counts.keys() - _SEAD_POSTURES
            or +Counter(native_counts) != actual
            or len(population) != _count(native.get("row_count"))
        ):
            raise ValueError("SEAD temporal values do not match the source roster")
        if published_counts is not None and published_counts != native_counts:
            raise ValueError(
                "The SEAD review disagrees with the current temporal source"
            )
    except FileNotFoundError as exc:
        return _missing(exc)
    except ValueError as exc:
        return _invalid(exc)
    if not population:
        return EvidenceOutcome("unavailable", "The SEAD review has no rows.")
    unresolved = native_counts.get("unresolved", 0)
    return _outcome(
        unresolved == 0,
        f"All {len(population)} SEAD review rows have a declared comparability posture.",
        f"{unresolved} of {len(population)} SEAD review rows have unresolved comparability.",
    )


def assess_temporal(evidence: EvidenceFiles) -> EvidenceOutcome:
    """Check both chronology reviews and their distinct record populations."""
    try:
        comparison = evidence.document(
            "animal_temporal_comparison_review.json",
            "animal-temporal-comparison-review.v1",
        )
        chronology = evidence.document(
            "animal_sample_chronology_review.json",
            "animal-sample-chronology-review.v1",
        )
        families = _keyed_rows(_review_rows(comparison, "family_rows"), "family_key")
        samples = _keyed_rows(_review_rows(chronology, "rows"), "repo_stable_sample_id")
        if not families or not samples:
            return EvidenceOutcome(
                "unavailable", "A temporal review has no evidence rows."
            )
        if families.keys() != {"animal_adna", "sead_context"}:
            raise ValueError(
                "The temporal comparison has a different evidence family set"
            )
        _strings([sample.get("project_accession") for sample in samples.values()])
        for field, counts_key, vocabulary in (
            (
                "chronology_evidence_class",
                "evidence_counts",
                ADNA_CHRONOLOGY_EVIDENCE_CLASSES,
            ),
            (
                "chronology_normalization_status",
                "normalization_counts",
                ADNA_CHRONOLOGY_NORMALIZATION_STATUSES,
            ),
        ):
            _reconcile_category_rows(
                [sample.get(field) for sample in samples.values()],
                chronology.get(counts_key),
                vocabulary,
            )
        populations = [(chronology, len(samples))] + [
            (family, _count(family.get("row_count"))) for family in families.values()
        ]
        for receipt, count in populations:
            _reconcile_counts(
                receipt.get("comparability_counts"),
                count,
                TEMPORAL_COMPARABILITY_POSTURES,
            )
            if not count:
                return EvidenceOutcome(
                    "unavailable", "A temporal comparison family has no evidence rows."
                )
        guard_findings = _strings(comparison.get("published_feature_guard_findings"))
    except FileNotFoundError as exc:
        return _missing(exc)
    except ValueError as exc:
        return _invalid(exc)
    return _outcome(
        not guard_findings,
        "The chronology and temporal reviews reconcile and report no publication guard findings.",
        "The temporal review reports publication guard findings.",
    )


def _has_region_agnostic_population(
    review: dict[str, object], counts: dict[str, object], blockers: list[str]
) -> bool:
    """Check the positive population gates of the versioned aDNA review."""
    required_populations = (
        "tracked_project_count",
        "tracked_paper_count",
        "tracked_supplement_count",
        "sample_row_count",
        "site_evidence_row_count",
        "chronology_row_count",
        "coordinate_row_count",
    )
    thresholds = _fields(review.get("readiness_thresholds"))
    if (
        _count(thresholds.get("minimum_region_agnostic_point_floor")) != 25
        or thresholds.get("minimum_region_agnostic_mapped_share") != 0.2
    ):
        raise ValueError("The v1 region-agnostic review thresholds differ")
    return (
        review.get("sample_database_claim_supported") is True
        and not blockers
        and all(_count(counts.get(key)) > 0 for key in required_populations)
        and _count(counts.get("published_atlas_point_count")) >= 25
        and _count(counts.get("papers_with_archived_supplements"))
        == _count(counts.get("tracked_paper_count"))
        and 5 * _count(counts.get("mapped_sample_count"))
        >= _count(counts.get("sample_row_count"))
    )
