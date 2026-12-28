"""Check the documentation evidence of the release assessment."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from ...documentation import build_repository_docs_scope_validation
from .records import (
    EvidenceFiles,
    EvidenceOutcome,
    _count,
    _invalid,
    _keyed_rows,
    _missing,
    _outcome,
    _reconcile_counts,
)

_DOCUMENT_POSTURES = frozenset(
    {"reader_ready", "structured_reference", "thin_structure", "link_farm_risk"}
)


def assess_documentation(
    evidence: EvidenceFiles, *, data_root: Path, docs_root: Path
) -> EvidenceOutcome:
    """Check live handbook coverage and the versioned page-review population."""
    scope = build_repository_docs_scope_validation(
        data_root=data_root, docs_root=docs_root, report_root=evidence.root
    )
    try:
        review = evidence.document(
            "report_narrative_quality_review.json",
            "report-narrative-quality-review.v2",
        )
        page_count = _count(review.get("page_count"))
        rows = _keyed_rows(review.get("rows"), "repository_path")
        counts = _reconcile_counts(review.get("quality_posture_counts"), page_count)
        postures = Counter(
            row.get("quality_posture")
            for row in rows.values()
            if isinstance(row.get("quality_posture"), str)
        )
        if (
            len(rows) != page_count
            or counts.keys() - _DOCUMENT_POSTURES
            or +Counter(counts) != postures
            or not isinstance(scope.get("overall_ok"), bool)
        ):
            raise ValueError("Documentation review rows and postures do not reconcile")
    except FileNotFoundError as exc:
        return _missing(exc)
    except ValueError as exc:
        return _invalid(exc)
    if not page_count:
        return EvidenceOutcome("unavailable", "The page review has no reviewed pages.")
    return _outcome(
        scope["overall_ok"] is True and not counts.get("link_farm_risk", 0),
        "Live handbook coverage and the reviewed page postures support this assessment.",
        "Handbook coverage or the reviewed page postures still require attention.",
    )


def assess_architecture(docs_root: Path) -> EvidenceOutcome:
    """Check that the published scope contract covers lineage and responsibilities."""
    path = docs_root / "public/pollenomics/foundation/publication-scope-model.md"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return EvidenceOutcome(
            "unavailable", "The publication scope contract is missing."
        )
    except (OSError, UnicodeError):
        return EvidenceOutcome(
            "invalid", "The publication scope contract is unreadable."
        )
    headings = set(text.splitlines())
    return _outcome(
        all(
            heading in headings
            for heading in (
                "# Publication Scope Model",
                "## Geographic Lineage",
                "## Scope Responsibilities",
                "## Eligibility, Generation, And Release Are Separate",
            )
        ),
        "The publication scope contract describes lineage, responsibilities, and release gates.",
        "The publication scope contract is incomplete.",
    )
