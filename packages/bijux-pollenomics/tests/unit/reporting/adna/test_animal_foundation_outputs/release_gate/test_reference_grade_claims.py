"""Qualify reference-grade context without accepting unidentified claims."""

from __future__ import annotations

import hashlib
import json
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
    "reader",
    ["animal_foundation_review.md", "animal_sample_database_review.md"],
)
def test_spaced_denials_are_approved_only_as_exact_reader_text(
    tmp_path: Path, reader: str
) -> None:
    relative = f"report/{reader}"
    route = load_routes()[f"docs/{relative}"]
    assert route.qualification is not None
    approved = next(
        f"**{label}.** {text}"
        for label, kind, text in route.qualification.reference_grade_contexts
        if kind == "denial" and "reference grade" in text
    )
    path = tmp_path / relative
    path.parent.mkdir()
    path.write_text(approved + "\n")
    assert reference_grade_findings(tmp_path) == []
    path.write_text(approved + " It is reference grade.\n")
    assert reference_grade_findings(tmp_path) == [f"{relative}:1"]
    path.write_text(approved.replace("reference grade", "reference-grade") + "\n")
    assert reference_grade_findings(tmp_path) == [f"{relative}:1"]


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
    with pytest.raises(ValueError, match="reviewed context registry"):
        parse_qualification(value, reader_path="docs/report/source.md")
    fields["unsupported_claim"] += " The surface is reference-grade."
    with pytest.raises(ValueError, match="differs from reviewed field"):
        parse_qualification(value)


def test_approved_quotation_is_bound_to_its_exact_reader_and_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.reporting.adna.foundation_outputs import reference_claims
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_qualifications,
    )

    reader = "docs/report/source.md"
    fields = {key: "neutral" for key, _ in FIELDS}
    fields["unsupported_claim"] = (
        'The source quoted "reference–grade" without admitting it.'
    )
    digest = hashlib.sha256(fields["unsupported_claim"].encode()).hexdigest()
    monkeypatch.setattr(
        scientific_qualifications,
        "REVIEWED_REFERENCE_GRADE_CONTEXTS",
        {(reader, "unsupported_claim", "quotation", digest)},
    )
    qualification = parse_qualification(
        {
            "fields": fields,
            "evidence_pins": [{"path": reader}],
            "reference_grade_contexts": [
                {"field": "unsupported_claim", "kind": "quotation", "sha256": digest}
            ],
        },
        reader_path=reader,
    )
    assert qualification is not None
    monkeypatch.setattr(
        reference_claims,
        "load_routes",
        lambda: {reader: SimpleNamespace(qualification=qualification)},
    )
    label, _, text = qualification.reference_grade_contexts[0]
    path = tmp_path / "report" / "source.md"
    path.parent.mkdir()
    path.write_text(f"**{label}.** {text}\n")
    assert reference_grade_findings(tmp_path) == []
    path.write_text(f"**{label}.** {text} It is reference grade.\n")
    assert reference_grade_findings(tmp_path) == ["report/source.md:1"]


def test_unreviewed_reference_grade_language_fails_closed(tmp_path: Path) -> None:
    path = tmp_path / "claim.md"
    path.write_text("This surface is reference-grade.\n")
    assert reference_grade_findings(tmp_path) == ["claim.md:1"]
    path.write_text("This surface is not reference-grade.\n")
    assert reference_grade_findings(tmp_path) == ["claim.md:1"]
    path.write_text("There is no claim here.\n")
    assert reference_grade_findings(tmp_path) == []


@pytest.mark.parametrize(
    "separator",
    ["-", "\u2010", "\u2011", "\u2012", "\u2013", "\u2014", " ", "  ", "\t"],
)
def test_reference_grade_equivalent_separators_fail_closed(
    tmp_path: Path, separator: str
) -> None:
    path = tmp_path / "claim.md"
    path.write_text(f"Neutral text.\nThis surface is Reference{separator}Grade.\n")
    assert reference_grade_findings(tmp_path) == ["claim.md:2"]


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


@pytest.mark.parametrize(
    "text",
    [
        "The dataset is reference-grade.",
        "This source is not reference-grade. The dataset is reference-grade.",
    ],
)
def test_matching_digest_and_denial_label_do_not_approve_affirmation(text: str) -> None:
    resource = (
        Path(__file__).resolve().parents[6]
        / "src/bijux_pollenomics/reporting/presentation/report_portal/scientific_accounts.json"
    )
    routes = json.loads(resource.read_bytes())["routes"]
    reader = "docs/report/animal_atlas_readiness.md"
    record = next(row for row in routes if row["reader_path"] == reader)[
        "qualification"
    ]
    record["fields"]["unsupported_claim"] = text
    record["reference_grade_contexts"][0]["sha256"] = hashlib.sha256(
        text.encode()
    ).hexdigest()
    with pytest.raises(ValueError, match="reviewed context registry"):
        parse_qualification(record, reader_path=reader)


def test_reviewed_context_cannot_be_moved_to_another_reader() -> None:
    resource = (
        Path(__file__).resolve().parents[6]
        / "src/bijux_pollenomics/reporting/presentation/report_portal/scientific_accounts.json"
    )
    routes = json.loads(resource.read_bytes())["routes"]
    reader = "docs/report/animal_atlas_readiness.md"
    record = next(row for row in routes if row["reader_path"] == reader)[
        "qualification"
    ]
    assert parse_qualification(record, reader_path=reader) is not None
    with pytest.raises(ValueError, match="reviewed context registry"):
        parse_qualification(record, reader_path="docs/report/other.md")


def test_removing_context_declaration_leaves_rendered_text_as_finding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace

    from bijux_pollenomics.reporting.adna.foundation_outputs import reference_claims

    routes = load_routes()
    reader = "docs/report/animal_atlas_readiness.md"
    route = routes[reader]
    assert route.qualification is not None
    label, _kind, text = route.qualification.reference_grade_contexts[0]
    path = tmp_path / "report" / "animal_atlas_readiness.md"
    path.parent.mkdir()
    path.write_text(f"**{label}.** {text}\n")
    routes[reader] = replace(
        route,
        qualification=replace(route.qualification, reference_grade_contexts=()),
    )
    monkeypatch.setattr(reference_claims, "load_routes", lambda: routes)
    assert reference_grade_findings(tmp_path) == ["report/animal_atlas_readiness.md:1"]


def test_removing_semantic_approval_refuses_existing_declaration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_qualifications,
    )

    approvals = scientific_qualifications.REVIEWED_REFERENCE_GRADE_CONTEXTS
    removed = next(
        item for item in approvals if item[0] == "docs/report/animal_atlas_readiness.md"
    )
    monkeypatch.setattr(
        scientific_qualifications,
        "REVIEWED_REFERENCE_GRADE_CONTEXTS",
        approvals - {removed},
    )
    with pytest.raises(ValueError, match="reviewed context registry"):
        load_routes()
