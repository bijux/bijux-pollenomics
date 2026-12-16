"""Elapsed age fields cannot inherit direct dating evidence from project metadata."""

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch
from bijux_pollenomics.adna.projects.evidence.chronology import rows as chronology_rows
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _resolve_chronology_source,
)
from bijux_pollenomics.adna.projects.sample_master import AdnaProjectSampleMasterRow


@pytest.fixture
def source_bound_epoch() -> Iterator[None]:
    with source_bound_chronology_epoch():
        yield


def _master(chronology_text: str) -> AdnaProjectSampleMasterRow:
    return AdnaProjectSampleMasterRow(
        species_latin_name="Equus caballus",
        species_common_name="horse",
        project_accession="PRJEB31613",
        repo_stable_sample_id="prjeb31613:batagai_5155",
        archive_native_sample_id="",
        paper_native_sample_label="Batagai_5155",
        supplementary_table_sample_label="Batagai_5155",
        preferred_sample_label="Batagai_5155",
        sample_basis="supplementary_table_sample_label_anchor",
        sample_evidence_status="direct_table_extracted",
        sample_lineage_path="source.xlsx",
        sample_lineage_locator="Sheet1!row24",
        sample_lineage_excerpt="Batagai_5155 | 5155",
        sample_identity_resolution="final",
        sample_ambiguity_note="",
        locality_text="Batagai",
        political_entity="Russia",
        latitude_text="67.5666667",
        longitude_text="134.7666667",
        chronology_text=chronology_text,
    )


@pytest.mark.usefixtures("source_bound_epoch")
def test_elapsed_age_does_not_inherit_mixed_project_radiocarbon_evidence() -> None:
    source = _resolve_chronology_source(
        master_row=_master("Age (years ago): 5155"),
        site_row=None,
        dating_basis="mixed_radiocarbon_and_archaeological_context",
    )
    assert source.chronology_evidence_class == "unresolved"
    assert source.chronology_precision_posture == "unresolved"
    assert source.chronology_normalization_status == "text_only_unparsed"
    assert source.time_start_bp is None
    assert source.time_end_bp is None


@pytest.mark.usefixtures("source_bound_epoch")
def test_explicit_row_evidence_survives_elapsed_scale_refusal() -> None:
    source = _resolve_chronology_source(
        master_row=replace(
            _master("Age (years ago): 5155"),
            chronology_evidence_class="direct_radiocarbon_date",
        ),
        site_row=None,
        dating_basis="mixed_radiocarbon_and_archaeological_context",
    )
    assert source.chronology_evidence_class == "direct_radiocarbon_date"
    assert source.time_start_bp is None
    assert source.time_end_bp is None


@pytest.mark.usefixtures("source_bound_epoch")
def test_explicit_bp_keeps_value_without_inventing_a_method() -> None:
    source = _resolve_chronology_source(
        master_row=_master("5155 BP"),
        site_row=None,
        dating_basis="mixed_radiocarbon_and_archaeological_context",
    )
    assert source.chronology_evidence_class == "unresolved"
    assert source.chronology_precision_posture == "unresolved"
    assert source.time_start_bp == 5155
    assert source.time_end_bp == 5155


@pytest.mark.usefixtures("source_bound_epoch")
def test_documented_row_method_preserves_direct_dating() -> None:
    source = _resolve_chronology_source(
        master_row=replace(
            _master("5155 BP"), chronology_evidence_class="direct_radiocarbon_date"
        ),
        site_row=None,
        dating_basis="mixed_radiocarbon_and_archaeological_context",
    )
    assert source.chronology_evidence_class == "direct_radiocarbon_date"
    assert (source.time_start_bp, source.time_end_bp) == (5155, 5155)


@pytest.mark.usefixtures("source_bound_epoch")
def test_missing_and_named_period_do_not_inherit_project_method() -> None:
    for text, expected in (
        ("-", "unresolved"),
        ("Epipaleolithic", "broad_period_label"),
    ):
        source = _resolve_chronology_source(
            master_row=_master(text),
            site_row=None,
            dating_basis="mixed_radiocarbon_and_archaeological_context",
        )
        assert source.chronology_evidence_class == expected
        assert (source.time_start_bp, source.time_end_bp) == (None, None)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("1234567890 BP", "source_chronology_numeric_width_unsupported"),
        ("1.5 BP", "source_chronology_numeric_form_unsupported"),
        ("6000-5700/5600 BCE", "source_chronology_numeric_form_unsupported"),
        ("100 ± -2 BP", "source_chronology_uncertainty_unparsed"),
    ],
)
@pytest.mark.usefixtures("source_bound_epoch")
def test_public_chronology_rows_keep_parser_refusal_unresolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str, reason: str
) -> None:
    master = replace(
        _master(text),
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_precision_posture="sample_precise_point",
    )
    monkeypatch.setattr(
        chronology_rows,
        "_project_by_accession",
        lambda _: SimpleNamespace(
            dating_basis="mixed_radiocarbon_and_archaeological_context"
        ),
    )
    monkeypatch.setattr(
        chronology_rows, "build_project_sample_master_rows", lambda *_: (master,)
    )
    monkeypatch.setattr(chronology_rows, "resolve_project_site_evidence", lambda _: ())
    (row,) = chronology_rows.build_project_sample_chronology_rows(
        tmp_path, "PRJEB31613"
    )
    assert row.chronology_text == text
    assert row.chronology_normalization_status == "text_only_unparsed"
    assert row.chronology_evidence_class == "unresolved"
    assert row.chronology_precision_posture == "unresolved"
    assert row.time_start_bp is None and row.time_end_bp is None
    assert reason in row.review_note


@pytest.mark.usefixtures("source_bound_epoch")
def test_public_chronology_keeps_slash_century_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    master = replace(
        _master("15/16th centuries"),
        chronology_evidence_class="archaeological_context_date",
        chronology_precision_posture="broad_period_only",
    )
    monkeypatch.setattr(
        chronology_rows,
        "_project_by_accession",
        lambda _: SimpleNamespace(dating_basis="archaeological_context"),
    )
    monkeypatch.setattr(
        chronology_rows, "build_project_sample_master_rows", lambda *_: (master,)
    )
    monkeypatch.setattr(chronology_rows, "resolve_project_site_evidence", lambda _: ())
    (row,) = chronology_rows.build_project_sample_chronology_rows(
        tmp_path, "PRJEB31613"
    )
    assert row.chronology_text == "15/16th centuries"
    assert row.chronology_evidence_class == "archaeological_context_date"
    assert row.chronology_precision_posture == "broad_period_only"
    assert row.time_start_bp is None and row.time_end_bp is None
    assert "Chronology parser refusal:" not in row.review_note


@pytest.mark.usefixtures("source_bound_epoch")
def test_complete_date_tokens_and_censored_claims_preserve_evidence() -> None:
    from bijux_pollenomics.adna.workflow.normalization.chronology import (
        normalize_chronology_text,
    )

    for text, expected in (("123456 BP", 123456), ("-123456 BP", -123456), ("0 BP", 0)):
        parsed = normalize_chronology_text(text)
        assert (parsed.time_start_bp, parsed.time_end_bp) == (expected, expected)
    for text in (
        "100,000 BP",
        "42.5 BP",
        "1000–500 BCE",
        "100 BCE - 100 CE",
        "6000-5700/5600 BCE",
        "source: > 100 BP",
        "source: ≤ -5 BP",
        "100 BCE to 100 CE",
        "100 BCE – 100 CE",
        "100 BCE through 100 CE",
        "100 BP to 200 BP",
        "older than 100 BP",
        "younger than 100 BP",
        "before 100 BCE",
        "100 to 200 BP",
        "between 100 and 200 BP",
        "between 100 and 200 BCE",
        "100 or 200 BCE",
        "100 to about 200 BP",
        "100 to ca. 200 BP",
        "from 100 until 200 BP",
        "between 100 years and 200 BP",
        "100 - ca. 200 BP",
        "at least approximately 100 BP",
        "over 100 BP",
        "under 100 BP",
        "more than 100 BP",
        "less than 100 BP",
        "at least 100 BP",
        "up to 100 BP",
    ):
        assert normalize_chronology_text(text).original_text == text
        source = _resolve_chronology_source(
            master_row=replace(
                _master(text), chronology_evidence_class="direct_radiocarbon_date"
            ),
            site_row=None,
            dating_basis="mixed_radiocarbon_and_archaeological_context",
        )
        assert (source.time_start_bp, source.time_end_bp) == (None, None)
        assert source.chronology_evidence_class == "unresolved"
    for text in ("about 100 BP", "ca. -100 BP", "source: approximately 100 BP"):
        parsed = normalize_chronology_text(text)
        assert (parsed.time_start_bp, parsed.time_end_bp) == (
            (-100, -100) if "-100" in text else (100, 100)
        )
    interval = normalize_chronology_text("1000-500 BCE")
    assert (interval.time_start_bp, interval.time_end_bp) == (2449, 2949)
