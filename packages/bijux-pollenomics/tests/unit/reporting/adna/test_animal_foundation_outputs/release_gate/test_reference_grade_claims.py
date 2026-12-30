"""Qualify reference-grade context without accepting unidentified claims."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna.foundation_outputs.reference_claims import (
    reference_grade_findings,
)
from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
    load_routes,
)
from bijux_pollenomics.reporting.presentation.report_portal.scientific_qualifications import (
    FIELDS,
    parse_qualification,
)


def test_retained_context_is_bound_to_exact_reader_and_statement(
    tmp_path: Path,
) -> None:
    route = load_routes()["docs/report/animal_atlas_readiness.md"]
    assert route.qualification is not None
    label, _kind, text = route.qualification.reference_grade_contexts[0]
    path = tmp_path / "report" / "animal_atlas_readiness.md"
    path.parent.mkdir()
    approved = f"**{label}.** {text}"
    path.write_text(approved + "\n")
    assert reference_grade_findings(tmp_path) == []
    path.write_text(approved + " The dataset is reference-grade.\n")
    assert reference_grade_findings(tmp_path) == ["report/animal_atlas_readiness.md:1"]
    path.write_text(approved + "\n")
    other = tmp_path / "unrelated.md"
    other.write_text(approved + "\n")
    assert reference_grade_findings(tmp_path) == ["unrelated.md:1"]


@pytest.mark.parametrize(
    ("kind", "text"),
    [
        ("denial", "This surface is not reference-grade."),
        (
            "quotation",
            'The historical source said "reference-grade" without admitting it here.',
        ),
        ("policy", "A reference-grade claim requires independent evidence."),
        (
            "future_requirement",
            "Independent review is required before reference-grade admission.",
        ),
    ],
)
def test_context_requires_exact_reviewed_field(kind: str, text: str) -> None:
    fields = {key: "neutral" for key, _ in FIELDS}
    fields["unsupported_claim"] = text
    digest = hashlib.sha256(fields["unsupported_claim"].encode()).hexdigest()
    value = {
        "fields": fields,
        "evidence_pins": [{"path": "docs/report/source.md"}],
        "reference_grade_contexts": [
            {"field": "unsupported_claim", "kind": kind, "sha256": digest}
        ],
    }
    assert parse_qualification(value) is not None
    fields["unsupported_claim"] += " The surface is reference-grade."
    with pytest.raises(ValueError, match="differs from reviewed field"):
        parse_qualification(value)


def test_unreviewed_reference_grade_language_fails_closed(tmp_path: Path) -> None:
    path = tmp_path / "claim.md"
    path.write_text("This surface is reference-grade.\n")
    assert reference_grade_findings(tmp_path) == ["claim.md:1"]
    path.write_text("This surface is not reference-grade.\n")
    assert reference_grade_findings(tmp_path) == ["claim.md:1"]
    path.write_text("There is no claim here.\n")
    assert reference_grade_findings(tmp_path) == []


def test_context_rejects_unknown_or_malformed_declarations() -> None:
    fields = {key: "neutral" for key, _ in FIELDS}
    fields["unsupported_claim"] = "This surface is not reference-grade."
    digest = hashlib.sha256(fields["unsupported_claim"].encode()).hexdigest()
    value = {
        "fields": fields,
        "evidence_pins": [{"path": "docs/report/source.md"}],
        "reference_grade_contexts": [
            {"field": "unsupported_claim", "kind": "affirmation", "sha256": digest}
        ],
    }
    with pytest.raises(ValueError, match="not qualified"):
        parse_qualification(value)
    value["reference_grade_contexts"] = [
        {"field": [], "kind": "denial", "sha256": digest}
    ]
    with pytest.raises(ValueError, match="not qualified"):
        parse_qualification(value)
