"""Supporting project membership and evidence claims in country output."""

from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna.country_outputs.models import (
    CountryAnimalOutputBundle,
)
from bijux_pollenomics.reporting.adna.country_outputs.projection.citations import (
    build_citation_rows,
)
from bijux_pollenomics.reporting.adna.country_outputs.projection.samples import (
    build_sample_rows,
)
from bijux_pollenomics.reporting.adna.country_outputs.projection.species import (
    build_species_rows,
)
from bijux_pollenomics.reporting.adna.country_outputs.publication.csv_exports import (
    write_country_animal_samples_csv,
)


def _locality() -> dict[str, object]:
    return {
        "species_latin_name": "Equus caballus",
        "species_common_name": "horse",
        "animal_scope": "domestic",
        "project_accession": "PRJEB1",
        "project_accessions": ["PRJEB1", "PRJEB2"],
        "site_record_id": "horse:site:one",
        "sample_record_ids": ["horse:sample:second"],
        "sample_count": 1,
        "country_assignment_confidence": "country_exact",
        "latitude_text": "57.25",
        "longitude_text": "16.5",
        "coordinate_basis": "named_site_geocoded",
        "coordinate_confidence": "approximate",
        "coordinate_source_artifact_path": "source/locality.csv",
        "coordinate_source_locator": "row 14",
        "paper_doi": "10.0000/first",
        "paper_title": "Primary project publication",
        "publication_year": 2015,
        "journal_title": "Journal A",
        "time_start_bp": None,
        "time_end_bp": None,
    }


def _sample() -> dict[str, object]:
    return {
        "species_latin_name": "Equus caballus",
        "locality_identity": {"stable_token": "horse:site:one"},
        "project_accession": "PRJEB2",
        "paper_doi": "10.0000/second",
        "publication": "Secondary project publication",
        "supplementary_source": "Supplement B",
    }


@pytest.mark.parametrize(
    "coordinates",
    [
        {},
        {"latitude_text": "58.1"},
        {"latitude_text": "58.1", "longitude_text": "17.2", "confidence": "exact"},
    ],
)
def test_admitted_locality_supplies_coordinate_claim_and_both_projects(
    tmp_path: Path, coordinates: dict[str, str]
) -> None:
    localities = [_locality()]
    sample_id = "horse:sample:second"
    rows = build_sample_rows(
        "Sweden", localities, {sample_id: _sample() | {"coordinates": coordinates}}
    )
    row = rows[0]
    assert row["project_accession"] == "PRJEB2"
    assert row["coordinate_claim_owner"] == "locality"
    assert (row["latitude_text"], row["longitude_text"]) == ("57.25", "16.5")
    assert row["coordinate_confidence"] == "approximate"
    assert row["coordinate_provenance_path"] == "source/locality.csv"
    assert row["coordinate_provenance_locator"] == "row 14"

    species = build_species_rows("Sweden", localities, rows)
    assert species[0]["curated_project_count"] == 2
    assert species[0]["project_accessions"] == ["PRJEB1", "PRJEB2"]
    citations = build_citation_rows("Sweden", localities, rows)
    assert [citation["paper_doi"] for citation in citations] == [
        "10.0000/first",
        "10.0000/second",
    ]
    assert citations[0]["sample_row_ids"] == []
    assert citations[1]["sample_row_ids"] == [sample_id]
    assert citations[1]["journal_title"] == ""

    bundle = CountryAnimalOutputBundle(
        "Sweden",
        "v66",
        "2026-01-01",
        tuple(rows),
        tuple(species),
        tuple(localities),
        tuple(citations),
        (),
        {},
        {},
    )
    assert bundle.as_dict()["total_projects"] == 2
    assert bundle.as_dict()["total_sample_rows"] == 1
    csv_path = tmp_path / "samples.csv"
    write_country_animal_samples_csv(csv_path, bundle)
    assert "coordinate_claim_owner" in csv_path.read_text().splitlines()[0]


def test_conflicting_papers_are_refused_independently_of_locality_order() -> None:
    first = _locality()
    conflict = first | {
        "site_record_id": "horse:site:two",
        "paper_doi": "10.0000/different",
        "paper_title": "Distinct publication",
        "publication_year": 2016,
    }
    rows = build_citation_rows("Sweden", [first, conflict], [])
    assert rows == build_citation_rows("Sweden", [conflict, first], [])
    assert (
        rows[0]["paper_doi"]
        == rows[0]["paper_title"]
        == rows[0]["publication_year"]
        == ""
    )
    assert rows[0]["source_posture"] == "conflicting_paper_references"
    assert rows[0]["locality_row_ids"] == ["horse:site:one", "horse:site:two"]
    assert rows[1]["paper_doi"] == ""


def test_sample_paper_title_cannot_inherit_the_locality_doi() -> None:
    row = build_sample_rows(
        "Sweden",
        [_locality()],
        {
            "horse:sample:second": _sample()
            | {
                "project_accession": "PRJEB1",
                "paper_doi": "",
            }
        },
    )[0]
    assert row["paper_title"] == "Secondary project publication"
    assert row["paper_doi"] == ""
