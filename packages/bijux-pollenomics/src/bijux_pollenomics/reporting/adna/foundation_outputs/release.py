"""Animal foundation release responsibilities."""

from __future__ import annotations

from math import isfinite
from pathlib import Path
from typing import Any, cast

from ....adna.governance.audit_catalogs import (
    build_overbroad_site_ledger,
    build_unresolved_site_ledger,
)
from ....adna.projects.evidence.localities import (
    build_project_locality_substitution_ledger,
)
from ....adna.projects.registry.sample_truth import build_project_locality_count_drift
from ..atlas_evidence_rows import build_tracked_animal_atlas_evidence_rows
from .reference_claims import reference_grade_findings
from .repository import (
    _load_all_project_sample_chronology_rows,
    _load_all_project_sample_site_rows,
    _load_all_sample_rows,
    _load_country_payloads,
)
from .validation import _check_row


def build_animal_publication_release_gate(
    *,
    data_root: Path,
    report_root: Path,
    docs_root: Path,
    point_payload: dict[str, Any],
    review_payload: dict[str, Any],
    sample_database_review_payload: dict[str, Any],
    intake_recovery_payload: dict[str, Any],
    temporal_comparison_payload: dict[str, Any],
) -> dict[str, Any]:
    """Fail publication when animal outputs overclaim or lose required traceability."""
    docs_paths = sorted(path for path in docs_root.rglob("*.md") if path.is_file())
    docs_text = "\n".join(
        path.read_text(encoding="utf-8") for path in docs_paths
    ).lower()
    all_species_claim = (
        "all-species animal map readiness" in docs_text
        or "all species animal map readiness" in docs_text
    )
    reference_grade_claims = reference_grade_findings(docs_root)
    country_payloads = _load_country_payloads(report_root)
    try:
        atlas_rows: list[dict[str, Any]] = [
            cast(dict[str, Any], row.as_dict())
            for row in build_tracked_animal_atlas_evidence_rows(data_root)
        ]
    except FileNotFoundError:
        atlas_rows = []
    unresolved_rows = build_unresolved_site_ledger(data_root)
    overbroad_rows = build_overbroad_site_ledger(data_root)
    project_locality_drift_rows = build_project_locality_count_drift(data_root)
    locality_substitution_rows = build_project_locality_substitution_ledger(data_root)
    sample_site_rows = _load_all_project_sample_site_rows(data_root)
    chronology_rows = _load_all_project_sample_chronology_rows(data_root)
    substitution_blocked_projects = {
        str(row.get("project_accession", "")).strip()
        for row in locality_substitution_rows
        if bool(row.get("publication_blocked"))
    }
    blocked_sample_site_rows = {
        str(row.get("repo_stable_sample_id", "")).strip(): row
        for row in sample_site_rows
        if str(row.get("locality_resolution_status", ""))
        in {
            "project_level_site_only",
            "region_only",
            "unresolved",
        }
        and str(row.get("repo_stable_sample_id", "")).strip()
    }
    sample_rows = _load_all_sample_rows(data_root)
    sample_master_ids = {
        str(row.get("identity", {}).get("stable_token", "")).strip(): str(
            row.get("master_id", "")
        ).strip()
        for row in sample_rows
        if str(row.get("identity", {}).get("stable_token", "")).strip()
    }
    blocked_exact_site_rows = [
        str(row.get("master_id", "")).strip()
        for row in sample_rows
        if str(row.get("master_id", "")).strip() in blocked_sample_site_rows
        and (
            _has_text_value(row.get("locality"))
            or _sample_row_has_numeric_coordinates(row)
        )
    ]
    blocked_atlas_rows = sorted(
        {
            str(point.get("feature_id", "")).strip()
            for point in point_payload["rows"]
            for sample_row in point.get("sample_rows", [])
            if sample_master_ids.get(
                str(sample_row.get("identity", {}).get("stable_token", "")).strip(),
                "",
            )
            in blocked_sample_site_rows
        }
    )
    chronology_blocked_master_ids = {
        str(row.get("repo_stable_sample_id", "")).strip(): row
        for row in chronology_rows
        if _chronology_row_blocks_publication(row)
    }
    blocked_country_chronology_rows = sorted(
        {
            str(sample_row.get("sample_record_id", "")).strip()
            for payload in country_payloads
            for sample_row in payload.get("sample_rows", [])
            if sample_master_ids.get(
                str(sample_row.get("sample_record_id", "")).strip(), ""
            )
            in chronology_blocked_master_ids
            and _sample_row_has_numeric_chronology(sample_row)
        }
    )
    blocked_atlas_chronology_rows = sorted(
        {
            str(point.get("feature_id", "")).strip()
            for point in point_payload["rows"]
            for sample_row in point.get("sample_rows", [])
            if sample_master_ids.get(
                str(sample_row.get("identity", {}).get("stable_token", "")).strip(),
                "",
            )
            in chronology_blocked_master_ids
            and _sample_row_has_numeric_chronology(sample_row)
        }
    )
    substitution_blocked_country_rows = sorted(
        {
            str(sample_row.get("sample_record_id", "")).strip()
            for payload in country_payloads
            for sample_row in payload.get("sample_rows", [])
            if str(sample_row.get("project_accession", "")).strip()
            in substitution_blocked_projects
        }
    )
    substitution_blocked_atlas_rows = sorted(
        {
            str(point.get("feature_id", "")).strip()
            for point in point_payload["rows"]
            if str(point.get("primary_project_accession", "")).strip()
            in substitution_blocked_projects
        }
    )
    unsupported_numeric_country_chronology_rows = sorted(
        {
            str(locality.get("feature_id", "")).strip()
            for payload in country_payloads
            for locality in payload.get("localities", [])
            if _unsupported_numeric_chronology_exposed(locality)
        }
    )
    unsupported_numeric_atlas_chronology_rows = sorted(
        {
            str(row.get("feature_id", "")).strip()
            for row in atlas_rows
            if _unsupported_numeric_chronology_exposed(row.get("chronology", {}))
        }
    )
    malformed_point_ids = sorted(
        {
            str(point.get("feature_id", "")).strip()
            for point in point_payload["rows"]
            for sample in point.get("sample_rows", [])
            if _invalid_sample_scalars(sample)
        }
    )
    malformed_country_sample_ids = sorted(
        {
            str(sample.get("sample_record_id", "")).strip()
            for payload in country_payloads
            for sample in payload.get("sample_rows", [])
            if _invalid_sample_scalars(sample)
        }
    )
    point_row_count = len(point_payload["rows"])
    declared_point_count = point_payload.get("row_count", point_row_count)
    point_count_matches = (
        type(declared_point_count) is int and declared_point_count == point_row_count
    )
    reference_grade_support_requirements = {
        "sample_database_artifacts_present": sample_database_review_payload[
            "sample_database_claim_supported"
        ]
        is True,
        "sample_evidence_reviews_present": bool(point_row_count)
        and point_count_matches,
        "map_outputs_present": sample_database_review_payload[
            "nordic_view_supported_now"
        ]
        is True,
    }
    reference_grade_support_ready = bool(
        review_payload["reference_grade_claim_allowed"] is True
        and all(reference_grade_support_requirements.values())
    )
    temporal_feature_findings = list(
        temporal_comparison_payload.get("published_feature_guard_findings", [])
    )
    checks = [
        _check_row(
            "published_points_keep_required_traceability",
            all(
                bool(row.get("sample_rows"))
                and bool(row.get("site_evidence"))
                and bool(row.get("coordinate_provenance"))
                and bool(str(row.get("paper_url", "")).strip())
                for row in point_payload["rows"]
            ),
            "Every published animal point keeps declared identity, site, coordinate, and citation traceability; provisional project context remains explicitly non-final sample evidence.",
            [
                str(row.get("feature_id", ""))
                for row in point_payload["rows"]
                if not (
                    bool(row.get("sample_rows"))
                    and bool(row.get("site_evidence"))
                    and bool(row.get("coordinate_provenance"))
                    and bool(str(row.get("paper_url", "")).strip())
                )
            ],
        ),
        _check_row(
            "project_recovery_guard_passes",
            bool(intake_recovery_payload["release_guard"]["passing"]),
            "The intake recovery guard confirms that no tracked project remains implausibly under-recovered; separate scientific-review and completeness blockers remain independently enforced.",
            []
            if bool(intake_recovery_payload["release_guard"]["passing"])
            else ["project_recovery_release_guard_still_failing"],
        ),
        _check_row(
            "project_locality_outputs_do_not_flatten_sample_site_disagreement",
            not project_locality_drift_rows,
            "Animal publication does not flatten multi-site sample evidence into one project-level locality claim.",
            [
                str(row.get("project_accession", ""))
                for row in project_locality_drift_rows
            ],
        ),
        _check_row(
            "blocked_sample_site_rows_do_not_publish_as_exact_sites_or_atlas_points",
            not (blocked_exact_site_rows or blocked_atlas_rows),
            "Sample rows without defensible sample-owned site assignment do not leak into exact site rows or atlas points.",
            blocked_exact_site_rows + blocked_atlas_rows,
        ),
        _check_row(
            "unresolved_sample_chronology_does_not_publish_in_country_or_atlas_outputs",
            not (blocked_country_chronology_rows or blocked_atlas_chronology_rows),
            "Published country and atlas outputs do not expose numeric chronology for unresolved or conflicting sample chronology rows.",
            blocked_country_chronology_rows + blocked_atlas_chronology_rows,
        ),
        _check_row(
            "project_level_locality_substitution_projects_do_not_publish_country_or_atlas_rows",
            not (substitution_blocked_country_rows or substitution_blocked_atlas_rows),
            "Projects whose locality evidence still collapses all samples into one blocked context do not leak into country or atlas publication.",
            substitution_blocked_country_rows + substitution_blocked_atlas_rows,
        ),
        _check_row(
            "numeric_chronology_keeps_supported_precision_posture",
            not (
                unsupported_numeric_country_chronology_rows
                or unsupported_numeric_atlas_chronology_rows
            ),
            "Public numeric chronology is limited to precise or explicitly caveated intervals; broad, unresolved, missing, and unknown precision postures remain nonnumeric.",
            unsupported_numeric_country_chronology_rows
            + unsupported_numeric_atlas_chronology_rows,
        ),
        _check_row(
            "published_sample_coordinates_and_ages_use_finite_numbers",
            not (malformed_point_ids or malformed_country_sample_ids),
            "Published coordinate and age fields use finite numbers or explicit missing values.",
            malformed_point_ids + malformed_country_sample_ids,
        ),
        _check_row(
            "point_review_count_matches_its_rows",
            point_count_matches,
            "The reviewed point count agrees with the actual point inventory.",
            [] if point_count_matches else ["point_row_count_mismatch"],
        ),
        _check_row(
            "temporal_semantics_keep_contextual_rows_from_looking_numeric",
            not temporal_feature_findings,
            "Published animal and context GeoJSON layers must carry temporal semantics and must not expose contextual-only rows as numeric comparisons.",
            temporal_feature_findings,
        ),
        _check_row(
            "docs_do_not_overclaim_all_species_map_readiness",
            not (all_species_claim and (unresolved_rows or overbroad_rows)),
            "Public docs do not claim all-species animal map readiness while blocking ledgers remain.",
            ["docs_claim_all_species_map_readiness"] if all_species_claim else [],
        ),
        _check_row(
            "docs_do_not_claim_reference_grade_without_support",
            not (reference_grade_claims and not reference_grade_support_ready),
            "Public docs do not claim the strongest posture before the sample database, evidence reviews, and map outputs all support it.",
            reference_grade_claims if not reference_grade_support_ready else [],
        ),
    ]
    overall_ok = all(bool(check["passed"]) for check in checks)
    return {
        "schema_version": "animal-publication-release-gate.v1",
        "overall_ok": overall_ok,
        "checks": checks,
        "reference_grade_claim_allowed": review_payload[
            "reference_grade_claim_allowed"
        ],
        "reference_grade_support_ready": reference_grade_support_ready,
        "reference_grade_support_requirements": reference_grade_support_requirements,
    }


def _chronology_row_blocks_publication(row: dict[str, Any]) -> bool:
    status = str(row.get("chronology_normalization_status", "")).strip()
    precision_posture = str(row.get("chronology_precision_posture", "")).strip()
    conflict_note = str(row.get("chronology_conflict_note", "")).strip()
    return (
        status == "unresolved"
        or precision_posture == "unresolved"
        or bool(conflict_note)
    )


_AGE_FIELDS = ("time_start_bp", "time_end_bp", "time_mean_bp")


def _finite_number(value: object) -> bool:
    return type(value) is int or (isinstance(value, float) and isfinite(value))


def _invalid_sample_scalars(row: dict[str, Any]) -> bool:
    coordinates = row.get("coordinates")
    chronology = row.get("chronology", row)
    for payload, fields in (
        (coordinates, ("latitude", "longitude")),
        (chronology, _AGE_FIELDS),
    ):
        if payload is None:
            continue
        if not isinstance(payload, dict):
            return True
        if any(
            payload.get(field) is not None and not _finite_number(payload[field])
            for field in fields
        ):
            return True
    return False


def _sample_row_has_numeric_coordinates(row: dict[str, Any]) -> bool:
    coordinates = row.get("coordinates", {})
    if not isinstance(coordinates, dict):
        return False
    return _finite_number(coordinates.get("latitude")) and _finite_number(
        coordinates.get("longitude")
    )


def _has_text_value(value: object) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and value.strip() != "site detail not yet extracted from tracked source support"
    )


def _sample_row_has_numeric_chronology(row: dict[str, Any]) -> bool:
    chronology = row.get("chronology", row)
    if not isinstance(chronology, dict):
        return False
    return any(_finite_number(chronology.get(field)) for field in _AGE_FIELDS)


def _unsupported_numeric_chronology_exposed(payload: dict[str, Any]) -> bool:
    explicit_posture = payload.get("chronology_precision_posture")
    precision_posture = (
        explicit_posture.strip() if isinstance(explicit_posture, str) else ""
    )
    if (
        explicit_posture is None
        or (isinstance(explicit_posture, str) and not precision_posture)
    ) and isinstance(payload.get("precision_posture"), str):
        precision_posture = str(payload.get("precision_posture", "")).strip()
    values = [payload[field] for field in _AGE_FIELDS if payload.get(field) is not None]
    if any(not _finite_number(value) for value in values):
        return True
    if precision_posture in {
        "sample_precise_point",
        "sample_precise_interval",
        "sample_approximate_or_modeled",
        "contextual_interval",
    }:
        return False
    return bool(values)
