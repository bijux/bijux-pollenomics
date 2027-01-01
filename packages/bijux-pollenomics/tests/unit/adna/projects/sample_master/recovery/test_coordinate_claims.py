"""Coordinate outputs retain a complete, compatible source claim."""

from dataclasses import replace
from itertools import permutations
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.projects.sample_master import service
from bijux_pollenomics.adna.projects.sample_master.models import (
    AdnaProjectSampleMasterRow,
)
from bijux_pollenomics.adna.workflow.normalization.primitives import (
    normalize_coordinate_resolution,
)
from bijux_pollenomics.adna.workflow.normalization.samples import (
    _sample_record_is_admissible,
)


def _row(latitude: str, longitude: str, locator: str) -> AdnaProjectSampleMasterRow:
    return AdnaProjectSampleMasterRow(
        species_latin_name="Sus scrofa",
        species_common_name="Pig",
        project_accession="PRJEB30282",
        repo_stable_sample_id="PRJEB30282:S1",
        archive_native_sample_id="S1",
        paper_native_sample_label="",
        supplementary_table_sample_label="",
        preferred_sample_label="S1",
        sample_basis="direct",
        sample_evidence_status="archive_native",
        sample_lineage_path="source.tsv",
        sample_lineage_locator=locator,
        sample_lineage_excerpt="",
        sample_identity_resolution="final",
        sample_ambiguity_note="",
        locality_text="A",
        political_entity="",
        latitude_text=latitude,
        longitude_text=longitude,
        chronology_text="",
    )


def _public_merge(
    monkeypatch: pytest.MonkeyPatch, root: Path, rows: list[AdnaProjectSampleMasterRow]
) -> AdnaProjectSampleMasterRow:
    monkeypatch.setattr(
        service, "_project_specific_sample_rows", lambda *_: tuple(rows)
    )
    result = service.build_project_sample_master_rows(root, "PRJEB30282")
    assert len(result) == 1
    return result[0]


def test_public_consumer_withholds_conflicting_coordinate_claims(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    first, second = _row("58", "", "row 1"), _row("59", "17", "row 2")
    for rows in ([first, second], [second, first]):
        merged = _public_merge(monkeypatch, tmp_path, rows)
        assert (merged.latitude_text, merged.longitude_text) == ("", "")
        assert merged.sample_identity_resolution == "final"
        for value in ("58", "59", "17", "row 1", "row 2", "source.tsv"):
            assert value in merged.sample_ambiguity_note
        normalized = normalize_coordinate_resolution(
            latitude_text=merged.latitude_text,
            longitude_text=merged.longitude_text,
            geographic_basis="supplementary_table_coordinates",
        )
        assert normalized.coordinate is None


def test_source_complete_pair_is_required_and_compatible(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    partial_lat = _row("58", "", "row 1")
    partial_lon = _row("", "17", "row 2")
    incomplete = _public_merge(monkeypatch, tmp_path, [partial_lat, partial_lon])
    assert (incomplete.latitude_text, incomplete.longitude_text) == ("", "")
    assert "row 1" in incomplete.sample_ambiguity_note
    assert "row 2" in incomplete.sample_ambiguity_note
    complete = _row("58.0", "17", "row 3")
    matched = _public_merge(monkeypatch, tmp_path, [complete, partial_lat, partial_lon])
    assert (matched.latitude_text, matched.longitude_text) == ("58.0", "17")
    assert matched.sample_ambiguity_note == ""
    conflict = replace(
        complete, latitude_text="58.00000000000000001", sample_lineage_locator="row 4"
    )
    refused = _public_merge(monkeypatch, tmp_path, [complete, conflict])
    assert (refused.latitude_text, refused.longitude_text) == ("", "")
    assert "row 4" in refused.sample_ambiguity_note


def test_withheld_claims_cannot_be_promoted_by_regrouping(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    first = _row("58", "", "row 1")
    second = _row("59", "17", "row 2")
    prior = _public_merge(monkeypatch, tmp_path, [first, second])
    third = _row("59", "17", "row 3")
    regrouped = _public_merge(monkeypatch, tmp_path, [prior, third])
    assert (regrouped.latitude_text, regrouped.longitude_text) == ("", "")
    assert prior.sample_ambiguity_note in regrouped.sample_ambiguity_note
    for value in ("row 1", "row 2", "row 3"):
        assert value in regrouped.sample_ambiguity_note
    for _ in range(8):
        regrouped = _public_merge(monkeypatch, tmp_path, [regrouped, third])
    assert len(regrouped.sample_ambiguity_note) < 3000
    for value in ("row 1", "row 2", "row 3"):
        assert value in regrouped.sample_ambiguity_note


def test_literal_withholding_marker_is_preserved_and_refuses(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    literal = "Source note says Coordinate claims withheld; pending review"
    first = replace(_row("58", "17", "row 1"), sample_ambiguity_note=literal)
    second = _row("58", "17", "row 2")
    merged = _public_merge(monkeypatch, tmp_path, [first, second])
    assert (merged.latitude_text, merged.longitude_text) == ("", "")
    assert literal in merged.sample_ambiguity_note


def test_coordinate_conflict_preserves_identity_and_evidence_obligations(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    literal = "unresolved owner || literal source note"
    ambiguous = replace(
        _row("58", "", "row 1"),
        sample_identity_resolution="ambiguous",
        sample_ambiguity_note=literal,
    )
    unrecovered = replace(
        _row("59", "17", "row 2"), sample_evidence_status="not_recovered"
    )
    final = _row("59", "17", "row 3")
    for group in permutations((ambiguous, unrecovered, final)):
        merged = _public_merge(monkeypatch, tmp_path, list(group))
        assert (merged.latitude_text, merged.longitude_text) == ("", "")
        assert merged.sample_identity_resolution == "ambiguous"
        assert literal in merged.sample_ambiguity_note
        assert "both recovered and non-recovered" in merged.sample_ambiguity_note
        assert not _sample_record_is_admissible(
            SimpleNamespace(
                sample_identity_resolution=merged.sample_identity_resolution,
                sample_evidence_status=merged.sample_evidence_status,
            )
        )
        prior = _public_merge(monkeypatch, tmp_path, list(group[:2]))
        regrouped = _public_merge(monkeypatch, tmp_path, [prior, group[2]])
        assert (regrouped.latitude_text, regrouped.longitude_text) == ("", "")
        assert regrouped.sample_identity_resolution == "ambiguous"
        assert literal in regrouped.sample_ambiguity_note

    provisional = replace(
        _row("58", "", "row 4"), sample_identity_resolution="provisional"
    )
    compatible = _public_merge(
        monkeypatch, tmp_path, [provisional, _row("58", "17", "row 5")]
    )
    assert (compatible.latitude_text, compatible.longitude_text) == ("58", "17")
    assert compatible.sample_identity_resolution == "provisional"


def test_public_sample_master_does_not_borrow_undated_method(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dated = replace(
        _row("58", "17", "row 1"),
        chronology_text="100 BP",
        chronology_dating_basis="archaeological context",
        chronology_evidence_class="archaeological_context",
        chronology_precision_posture="contextual_interval",
    )
    undated = replace(
        dated,
        chronology_text="",
        chronology_dating_basis="direct radiocarbon",
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_precision_posture="sample_precise_point",
        sample_lineage_locator="row 2",
    )
    for rows in ([dated, undated], [undated, dated]):
        result = _public_merge(monkeypatch, tmp_path, rows)
        assert result.chronology_text == "100 BP"
        assert result.chronology_dating_basis == "archaeological context"
        assert result.chronology_evidence_class == "archaeological_context"
        assert result.chronology_precision_posture == "contextual_interval"
        assert "row 1" in result.sample_lineage_locator
        assert "row 2" in result.sample_lineage_locator


def test_public_sample_master_withholds_qualifications_for_conflicting_dates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first = replace(
        _row("58", "17", "row 1"),
        chronology_text="100 BP",
        chronology_dating_basis="",
        chronology_evidence_class="",
        chronology_precision_posture="",
    )
    second = replace(
        first,
        chronology_text="200 BP",
        chronology_dating_basis="radiocarbon",
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_precision_posture="sample_precise_point",
        sample_lineage_locator="row 2",
    )
    for rows in ([first, second], [second, first]):
        result = _public_merge(monkeypatch, tmp_path, rows)
        assert result.sample_identity_resolution == "ambiguous"
        assert result.chronology_dating_basis == ""
        assert result.chronology_evidence_class == "unresolved"
        assert result.chronology_precision_posture == "unresolved"
        assert "Chronology qualifications withheld" in result.sample_ambiguity_note
        assert "row 1" in result.sample_lineage_locator
        assert "row 2" in result.sample_lineage_locator
