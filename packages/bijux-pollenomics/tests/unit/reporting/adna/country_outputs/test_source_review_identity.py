"""Review lookups cannot turn a missing accession into an owner."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna.animal_localities import review


def test_review_refuses_null_accession(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = {"accepted_projects": [{"project_accession": None}]}
    monkeypatch.setattr(
        review, "read_point_file", lambda *_: json.dumps(payload).encode()
    )
    with pytest.raises(ValueError, match="project_accession"):
        review._load_review_lookup(tmp_path)


def test_review_keeps_literal_none_and_omits_null_descriptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = {"accepted_projects": [{"project_accession": "None", "reason": None}]}
    monkeypatch.setattr(
        review, "read_point_file", lambda *_: json.dumps(payload).encode()
    )
    rows = review._load_review_lookup(tmp_path)
    assert rows["None"]["reason"] == ""


def test_source_lookup_refuses_null_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna.governance.atlas_candidates import source_records

    payload = {
        "coordinate_provenance": [{"project_accession": None, "site_label": "site"}]
    }
    monkeypatch.setattr(
        source_records, "read_point_file", lambda *_: json.dumps(payload).encode()
    )
    with pytest.raises(ValueError, match="project_accession"):
        source_records._load_coordinate_provenance_lookup(tmp_path)


def test_candidate_row_retains_null_as_missing_not_literal() -> None:
    from bijux_pollenomics.adna.governance.atlas_candidates.row_factory import (
        _build_evidence_row,
    )

    row = _build_evidence_row(
        species_slug="sus-scrofa",
        locality={
            "species_latin_name": "Sus scrofa",
            "sample_ids": [],
            "sample_count": 0,
            "coordinates": {"latitude": 1.0, "longitude": 2.0},
            "chronology": {},
        },
        site_identity={},
        coordinates={},
        provenance={"source_artifact_path": None},
        site_evidence={"source_artifact_path": None},
        citation={},
        review={},
        animal_scope="domesticated_core",
        project_accessions=("PRJ1",),
        primary_project_accession="PRJ1",
        site_record_id="site-1",
        latitude=1.0,
        longitude=2.0,
        sample_rows=(),
    )
    assert row.coordinate_source_artifact_path == ""
    assert row.source_artifact_path == ""


def test_typed_locality_preserves_missing_optional_text_and_requires_owner() -> None:
    from bijux_pollenomics.reporting.adna.atlas_evidence_rows.localities import (
        _parse_locality_summary,
    )

    payload: dict[str, object] = {
        "identity": {"stable_token": "None", "namespace": None, "locality_text": None},
        "species_latin_name": "Sus scrofa",
        "source_family": None,
        "sample_namespace": None,
        "original_location_text": None,
        "coordinates": {},
        "chronology": {},
    }
    result = _parse_locality_summary(payload)
    assert result.identity.stable_token == "None"
    assert result.identity.namespace == ""
    assert result.original_location_text == ""
    payload["identity"] = {"stable_token": None}
    with pytest.raises(ValueError, match="stable_token"):
        _parse_locality_summary(payload)


def test_typed_locality_refuses_null_sample_identity() -> None:
    from bijux_pollenomics.reporting.adna.atlas_evidence_rows.localities import (
        _parse_locality_summary,
    )

    payload: dict[str, object] = {
        "identity": {"stable_token": "site-1"},
        "species_latin_name": "Sus scrofa",
        "sample_ids": [None],
        "sample_count": 1,
        "coordinates": {},
        "chronology": {},
    }
    with pytest.raises(ValueError, match="sample IDs"):
        _parse_locality_summary(payload)


def test_lookup_refuses_missing_site_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna.governance.atlas_candidates import source_records

    payload = {"site_evidence": [{"project_accession": "PRJ1", "site_label": None}]}
    monkeypatch.setattr(
        source_records, "read_point_file", lambda *_: json.dumps(payload).encode()
    )
    with pytest.raises(ValueError, match="site_label"):
        source_records._load_site_evidence_lookup(tmp_path)


def test_accountability_lookup_refuses_null_sample_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna.governance.audit_catalogs import repository

    sample_file = tmp_path / "species" / "normalized" / "sample_records.json"
    sample_file.parent.mkdir(parents=True)
    sample_file.write_text(
        json.dumps({"samples": [{"identity": {"stable_token": None}}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(repository, "adna_species_dir", lambda _: tmp_path)
    with pytest.raises(ValueError, match="Missing canonical sample identity"):
        repository._load_all_sample_rows_by_id(tmp_path)
