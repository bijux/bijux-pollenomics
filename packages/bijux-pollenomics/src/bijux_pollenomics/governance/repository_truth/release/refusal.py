"""Final-release language refusal criteria."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from .evidence.chronology import assess_extraction, assess_sead, assess_temporal
from .evidence.documentation import assess_architecture, assess_documentation
from .evidence.geography import assess_geography, assess_maps
from .evidence.records import EvidenceFiles, EvidenceOutcome

_POLICY_HOLD = {
    "active": True,
    "reason": "Final-release wording requires a separately reviewed publication decision.",
    "required_review": (
        "Approve the exact claim and release revision against the current scoped evidence, "
        "remaining refusals, and accountable publication policy."
    ),
}


def _release_refusal_row(
    dimension_key: str, outcome: EvidenceOutcome, evidence_anchors: list[str]
) -> dict[str, object]:
    return {
        "dimension_key": dimension_key,
        "ready_for_final_release_language": outcome.supported,
        "evidence_status": outcome.status,
        "finding": outcome.finding,
        "evidence_anchors": evidence_anchors,
    }


def build_repository_final_release_refusal(
    *,
    data_root: Path,
    docs_root: Path,
    report_root: Path,
) -> dict[str, object]:
    """Assess evidence dimensions separately from the standing publication hold."""
    evidence = EvidenceFiles(report_root)
    sources = EvidenceFiles(data_root)
    rows = [
        _release_refusal_row(
            "architecture",
            assess_architecture(docs_root),
            ["docs/public/pollenomics/foundation/publication-scope-model.md"],
        ),
        _release_refusal_row(
            "data_recovery",
            assess_extraction(evidence),
            ["docs/report/animal_sample_database_review.json"],
        ),
        _release_refusal_row(
            "map_scope",
            assess_maps(evidence),
            [
                "docs/report/world/world_bundle.json",
                "docs/report/regions/europe-plus/europe-plus_bundle.json",
                "docs/report/regions/nordic/nordic_bundle.json",
            ],
        ),
        _release_refusal_row(
            "temporal_semantics",
            assess_temporal(evidence),
            [
                "docs/report/animal_temporal_comparison_review.json",
                "docs/report/animal_sample_chronology_review.json",
            ],
        ),
        _release_refusal_row(
            "sead_treatment",
            assess_sead(evidence, sources),
            [
                "data/sead/review/temporal_review.json",
                "docs/report/repository_sead_legibility_review.json",
            ],
        ),
        _release_refusal_row(
            "docs_clarity",
            assess_documentation(evidence, data_root=data_root, docs_root=docs_root),
            [
                "docs/report/repository_docs_scope_validation.json",
                "docs/report/report_narrative_quality_review.json",
            ],
        ),
        _release_refusal_row(
            "geographic_extensibility",
            assess_geography(evidence),
            [
                "docs/report/publication_country_onboarding_contract.json",
                "docs/report/publication_geography_registry.json",
                "docs/report/publication_geography_subset_validation.json",
            ],
        ),
    ]
    blocking_dimensions = [
        row["dimension_key"]
        for row in rows
        if row["ready_for_final_release_language"] is not True
    ]
    return {
        "schema_version": "repository-final-release-refusal.v1",
        "final_release_language_allowed": False,
        "overall_posture": "final_release_language_refused",
        "publication_policy_hold": dict(_POLICY_HOLD),
        "blocking_dimension_count": len(blocking_dimensions),
        "blocking_dimensions": blocking_dimensions,
        "report_evidence_sha256": dict(sorted(evidence.input_sha256.items())),
        "data_evidence_sha256": dict(sorted(sources.input_sha256.items())),
        "rows": rows,
    }


def render_repository_final_release_refusal_markdown(payload: dict[str, object]) -> str:
    """Render the policy hold and individual evidence dispositions."""
    hold = cast(dict[str, object], payload.get("publication_policy_hold", _POLICY_HOLD))
    lines = [
        "# Repository final release refusal",
        "",
        f"- Overall posture: `{payload['overall_posture']}`",
        f"- Final release language allowed: `{str(payload['final_release_language_allowed']).lower()}`",
        f"- Blocking evidence dimensions: `{payload['blocking_dimension_count']}`",
        f"- {hold['reason']}",
        f"- {hold['required_review']}",
        "",
        "| Dimension | Evidence status | Finding |",
        "| --- | --- | --- |",
    ]
    for row in cast(list[dict[str, object]], payload["rows"]):
        lines.append(
            f"| `{row['dimension_key']}` | `{row.get('evidence_status', 'legacy_unassessed')}` | {row['finding']} |"
        )
    return "\n".join(lines) + "\n"
