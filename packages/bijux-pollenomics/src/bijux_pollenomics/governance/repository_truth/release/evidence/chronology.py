"""Assess chronological and historical extraction evidence for release diagnostics."""

from __future__ import annotations

from collections import Counter

from .records import (
    EvidenceFiles,
    EvidenceOutcome,
    _count,
    _fields,
    _invalid,
    _keyed_rows,
    _missing,
    _outcome,
    _reconcile_counts,
    _review_rows,
    _strings,
)

_SEAD_POSTURES = frozenset(
    {
        "unresolved",
        "contextual_label_only",
        "mixed_interval_and_context",
        "numeric_interval_with_caveat",
        "numeric_interval",
    }
)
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
        if declared and (not samples or not papers or not mapped or blockers):
            raise ValueError(
                "Positive extraction readiness lacks an eligible population"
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
    """Check both chronology reviews and their declared record populations."""
    try:
        comparison = evidence.document(
            "animal_temporal_comparison_review.json",
            "animal-temporal-comparison-review.v1",
        )
        chronology = evidence.document(
            "animal_sample_chronology_review.json",
            "animal-sample-chronology-review.v1",
        )
        if not _review_rows(comparison, "family_rows") or not _review_rows(
            chronology, "rows"
        ):
            return EvidenceOutcome(
                "unavailable", "A temporal review has no evidence rows."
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
