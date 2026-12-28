"""Evidence-scoped editorial indicators for the repository release dashboard."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from ..metrics import SCORE_MAX
from ..sources.explainers import build_repository_source_explainer_audit
from .evidence.chronology import assess_extraction, assess_temporal
from .evidence.documentation import assess_architecture, assess_documentation
from .evidence.geography import assess_geography, assess_maps
from .evidence.records import EvidenceFiles, EvidenceOutcome

_SCORE_POLICY = (
    "Editorial indicators use a fixed roster. Four indicates supported evidence, "
    "two indicates a reviewed refusal or limitation, and zero indicates unavailable "
    "or invalid evidence. The average is descriptive and conveys no publication approval."
)


def _credibility_row(
    dimension_key: str,
    display_name: str,
    outcome: EvidenceOutcome,
    evidence_anchors: list[str],
) -> dict[str, object]:
    return {
        "dimension_key": dimension_key,
        "display_name": display_name,
        "score": {"supported": SCORE_MAX, "refused": 2}.get(outcome.status, 0),
        "evidence_status": outcome.status,
        "finding": outcome.finding,
        "evidence_anchors": evidence_anchors,
    }


def _assess_naming(docs_root: Path) -> EvidenceOutcome:
    try:
        root_readme = (docs_root.parent / "README.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        return EvidenceOutcome("unavailable", "The root landing page is missing.")
    except (OSError, UnicodeError):
        return EvidenceOutcome("invalid", "The root landing page could not be read.")
    if not root_readme.strip():
        return EvidenceOutcome("invalid", "The root landing page is empty.")
    legacy_prefixes = (
        "docs/report/nordic-atlas/",
        "docs/report/sweden/",
        "docs/report/norway/",
        "docs/report/finland/",
        "docs/report/denmark/",
    )
    if any(prefix in root_readme for prefix in legacy_prefixes):
        return EvidenceOutcome(
            "refused", "The root landing links to legacy publication paths."
        )
    return EvidenceOutcome(
        "supported", "No legacy publication path was found on the root landing."
    )


def _assess_explainers(audit: dict[str, object]) -> EvidenceOutcome:
    rows = cast(list[dict[str, object]], audit["rows"])
    required = [row for row in rows if row["surface_kind"] == "source_family"]
    available = sum(row["status"] == "present_useful_form" for row in required)
    if not available:
        return EvidenceOutcome(
            "unavailable",
            "No required source-family explainer passed its content check.",
        )
    finding = f"{available} of {len(required)} required source-family explainers passed their content checks."
    if available != len(required):
        return EvidenceOutcome("refused", finding)
    return EvidenceOutcome("supported", finding)


def build_repository_credibility_dashboard(
    *,
    data_root: Path,
    docs_root: Path,
    report_root: Path,
) -> dict[str, object]:
    """Describe the evidence statuses and the fixed editorial scoring method."""
    explainer_audit = build_repository_source_explainer_audit(
        data_root=data_root, docs_root=docs_root, report_root=report_root
    )
    evidence = EvidenceFiles(report_root)
    rows = [
        _credibility_row(
            "architecture_clarity",
            "Architecture clarity",
            assess_architecture(docs_root),
            ["docs/public/pollenomics/foundation/publication-scope-model.md"],
        ),
        _credibility_row(
            "naming_quality",
            "Naming quality",
            _assess_naming(docs_root),
            ["README.md"],
        ),
        _credibility_row(
            "source_family_coverage",
            "Source-family coverage",
            _assess_explainers(explainer_audit),
            ["docs/report/repository_source_explainer_audit.json"],
        ),
        _credibility_row(
            "extraction_completeness",
            "Extraction completeness",
            assess_extraction(evidence),
            ["docs/report/animal_sample_database_review.json"],
        ),
        _credibility_row(
            "chronology_integrity",
            "Chronology integrity",
            assess_temporal(evidence),
            [
                "docs/report/animal_temporal_comparison_review.json",
                "docs/report/animal_sample_chronology_review.json",
            ],
        ),
        _credibility_row(
            "geographic_extensibility",
            "Geographic extensibility",
            assess_geography(evidence),
            [
                "docs/report/publication_geography_registry.json",
                "docs/report/publication_country_onboarding_contract.json",
                "docs/report/publication_geography_subset_validation.json",
            ],
        ),
        _credibility_row(
            "map_coherence",
            "Map coherence",
            assess_maps(evidence),
            [
                "docs/report/world/world_bundle.json",
                "docs/report/regions/europe-plus/europe-plus_bundle.json",
                "docs/report/regions/nordic/nordic_bundle.json",
            ],
        ),
        _credibility_row(
            "docs_usability",
            "Docs usability",
            assess_documentation(evidence, data_root=data_root, docs_root=docs_root),
            [
                "docs/report/report_narrative_quality_review.json",
                "docs/report/repository_docs_scope_validation.json",
            ],
        ),
    ]
    average_score = round(sum(cast(int, row["score"]) for row in rows) / len(rows), 2)
    return {
        "schema_version": "repository-credibility-dashboard.v1",
        "overall_posture": (
            "credible_but_still_recovery_bound"
            if average_score >= 3.25
            else "credibility_still_fragile"
        ),
        "score_policy": _SCORE_POLICY,
        "average_score": average_score,
        "report_evidence_sha256": dict(sorted(evidence.input_sha256.items())),
        "rows": rows,
    }


def render_repository_credibility_dashboard_markdown(payload: dict[str, object]) -> str:
    """Render the editorial score with its evidence statuses and scope."""
    lines = [
        "# Repository credibility dashboard",
        "",
        f"- Overall posture: `{payload['overall_posture']}`",
        f"- Average editorial score: `{payload['average_score']}` / `{SCORE_MAX}`",
        f"- {payload.get('score_policy', 'This receipt predates the current evidence scoring policy.')}",
        "",
        "| Dimension | Evidence status | Score | Finding |",
        "| --- | --- | --- | --- |",
    ]
    for row in cast(list[dict[str, object]], payload["rows"]):
        lines.append(
            f"| {row['display_name']} | `{row.get('evidence_status', 'legacy_unassessed')}` | `{row['score']}` | {row['finding']} |"
        )
    return "\n".join(lines) + "\n"
