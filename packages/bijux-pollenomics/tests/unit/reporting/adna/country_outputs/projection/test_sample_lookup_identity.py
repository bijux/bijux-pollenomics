"""Country sample joins require unambiguous stable identities."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna.country_outputs.projection.samples import (
    build_sample_rows,
    load_country_sample_lookup,
)


def _samples(root: Path, species: str, rows: list[dict[str, object]]) -> None:
    path = root / "adna" / "species" / species / "normalized" / "sample_records.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"samples": rows}), encoding="utf-8")


@pytest.mark.parametrize("same_file", [True, False])
@pytest.mark.parametrize("identical", [True, False])
def test_duplicate_sample_tokens_refuse_even_when_rows_match(
    tmp_path: Path, same_file: bool, identical: bool
) -> None:
    first = {"identity": {"stable_token": "animal:sample:one"}, "sample_basis": "a"}
    second = {
        "identity": {"stable_token": " animal:sample:one "},
        "sample_basis": "a" if identical else "b",
    }
    if identical:
        second["identity"] = first["identity"]
    _samples(tmp_path, "one", [first, second] if same_file else [first])
    if not same_file:
        _samples(tmp_path, "two", [second])
    with pytest.raises(ValueError, match="duplicate animal sample stable token"):
        load_country_sample_lookup(tmp_path)


def test_distinct_sample_tokens_remain_joinable(tmp_path: Path) -> None:
    _samples(tmp_path, "one", [{"identity": {"stable_token": "one:sample:a"}}])
    _samples(tmp_path, "two", [{"identity": {"stable_token": "two:sample:a"}}])
    assert set(load_country_sample_lookup(tmp_path)) == {"one:sample:a", "two:sample:a"}


@pytest.mark.parametrize("row", [None, {"identity": {"stable_token": None}}, {}])
def test_filesystem_lookup_refuses_malformed_or_unidentified_members(
    tmp_path: Path, row: object
) -> None:
    path = tmp_path / "adna/species/one/normalized/sample_records.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"samples": [row]}), encoding="utf-8")
    with pytest.raises(ValueError, match="country animal sample"):
        load_country_sample_lookup(tmp_path)


def test_projection_uses_each_samples_project_and_checks_locality_membership() -> None:
    locality: dict[str, object] = {
        "species_latin_name": "Equus caballus",
        "site_record_id": "horse:site:one",
        "project_accession": "first",
        "paper_title": "first project paper",
        "paper_doi": "10.0000/first",
        "project_accessions": ["first", "second"],
        "sample_record_ids": ["sample:one"],
    }
    owned: dict[str, object] = {
        "species_latin_name": "Equus caballus",
        "locality_identity": {"stable_token": "horse:site:one"},
        "project_accession": "second",
    }
    row = build_sample_rows("Sweden", [locality], {"sample:one": owned})[0]
    assert row["project_accession"] == "second"
    assert row["paper_title"] == row["paper_doi"] == ""
    with pytest.raises(ValueError, match="sample identity is unresolved"):
        build_sample_rows("Sweden", [locality], {})
    for changes in (
        {"project_accession": "other"},
        {"species_latin_name": "Equus asinus"},
        {"locality_identity": {"stable_token": "horse:site:other"}},
    ):
        with pytest.raises(ValueError, match="sample ownership differs"):
            build_sample_rows("Sweden", [locality], {"sample:one": owned | changes})
