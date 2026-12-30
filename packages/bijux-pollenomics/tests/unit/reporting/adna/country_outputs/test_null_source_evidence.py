"""Missing paths do not establish backing or become source identities."""

from __future__ import annotations

from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna.country_outputs.projection.samples import (
    build_sample_rows,
)
from bijux_pollenomics.reporting.adna.country_outputs.projection.species import (
    build_species_rows,
)
from bijux_pollenomics.reporting.adna.country_outputs.projection.summaries import (
    build_evidence_quality_summary,
    build_traceability_summary,
)


@pytest.mark.parametrize("missing", [None, "", "   "])
def test_missing_paths_do_not_establish_backing(missing: str | None) -> None:
    row: dict[str, object] = {
        "sample_record_id": "sample-1",
        "sample_lineage_path": missing,
        "site_evidence_path": missing,
        "chronology_provenance_path": missing,
        "coordinate_provenance_path": missing,
    }
    quality = build_evidence_quality_summary(sample_rows=[row], species_rows=[])
    for field in (
        "sample_lineage_backed_sample_count",
        "site_evidence_backed_sample_count",
        "chronology_provenance_backed_sample_count",
        "coordinate_provenance_backed_sample_count",
    ):
        assert quality[field] == 0
    trace = build_traceability_summary(sample_rows=[row], locality_rows=[])
    assert trace["sample_lineage_paths"] == []
    assert trace["chronology_provenance_paths"] == []
    assert trace["coordinate_provenance_paths"] == []


def test_literal_none_is_a_real_source_value() -> None:
    row: dict[str, object] = {
        "sample_record_id": "None",
        "sample_lineage_path": "None",
        "sample_lineage_locator": "row 1",
    }
    quality = build_evidence_quality_summary(sample_rows=[row], species_rows=[])
    assert quality["sample_lineage_backed_sample_count"] == 1
    trace = build_traceability_summary(sample_rows=[row], locality_rows=[])
    assert trace["sample_record_ids"] == ["None"]
    assert trace["sample_lineage_paths"] == ["None"]


@pytest.mark.parametrize("missing", [None, "", "   "])
def test_missing_sample_identity_is_refused(missing: str | None) -> None:
    with pytest.raises(ValueError, match="sample_record_id"):
        build_traceability_summary(
            sample_rows=[{"sample_record_id": missing}], locality_rows=[]
        )


def test_atlas_accountability_rejects_null_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.adna.governance import atlas_candidates
    from bijux_pollenomics.adna.governance.audit_catalogs import atlas_accountability

    sample = {
        "species_latin_name": "Sus scrofa",
        "project_accession": "PRJ1",
        "sample_lineage_path": None,
        "chronology_provenance_path": None,
        "locality_identity": {"stable_token": "site-1"},
    }
    row = SimpleNamespace(
        sample_record_ids=("sample-1",),
        site_record_id="site-1",
        evidence_row_id="row-1",
        species_latin_name="Sus scrofa",
        primary_project_accession="PRJ1",
        project_accessions=("PRJ1",),
        sample_chronologies=(),
        source_artifact_path="site.json",
        source_locator="row-1",
        coordinate_source_artifact_path="coords.json",
        coordinate_source_locator="row-1",
        chronology=SimpleNamespace(original_text="", evidence_class="unresolved"),
    )
    monkeypatch.setattr(
        atlas_accountability,
        "_load_all_sample_rows_by_id",
        lambda _: {"sample-1": sample},
    )
    monkeypatch.setattr(
        atlas_candidates, "build_tracked_animal_atlas_evidence_rows", lambda _: (row,)
    )
    output = atlas_accountability.build_animal_atlas_candidate_accountability(tmp_path)
    result = output["rows"][0]
    assert result["sample_lineage_present"] is False
    assert result["chronology_evidence_present"] is False
    assert result["sample_lineage_paths"] == []
    assert result["chronology_provenance_paths"] == []
    assert result["fully_accountable"] is False


def test_country_projection_counts_only_complete_declared_references() -> None:
    locality: dict[str, object] = {
        "species_latin_name": "Sus scrofa",
        "species_common_name": "pig",
        "animal_scope": "domesticated_core",
        "site_record_id": "site-1",
        "sample_record_ids": ["sample-1"],
        "project_accession": "PRJ1",
        "project_accessions": ["PRJ1"],
        "coordinate_basis": "source",
        "coordinate_confidence": None,
        "country_assignment_confidence": "country_exact",
        "coordinate_source_artifact_path": "coords.json",
        "coordinate_source_locator": None,
        "source_artifact_path": None,
        "source_locator": "sheet 1",
    }
    sample: dict[str, object] = {
        "project_accession": "PRJ1",
        "species_latin_name": "Sus scrofa",
        "locality_identity": {"stable_token": "site-1"},
        "identity": {"namespace": None},
        "sample_lineage_path": "lineage.json",
        "sample_lineage_locator": "row 3",
        "chronology_provenance_path": None,
        "chronology_provenance_locator": None,
    }
    rows = build_sample_rows("Sweden", [locality], {"sample-1": sample})
    assert rows[0]["sample_namespace"] == ""
    assert rows[0]["site_evidence_path"] == ""
    assert rows[0]["chronology_provenance_path"] == ""
    species = build_species_rows("Sweden", [locality], rows)
    quality = build_evidence_quality_summary(sample_rows=rows, species_rows=species)
    for key, expected in (
        ("site_evidence_backed_sample_count", 0),
        ("coordinate_provenance_backed_sample_count", 0),
        ("chronology_provenance_backed_sample_count", 0),
        ("sample_lineage_backed_sample_count", 1),
    ):
        assert quality[key] == species[0][key] == expected
