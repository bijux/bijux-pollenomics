"""Country animal GeoJSON only publishes geographic numeric positions."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna.country_outputs.models import (
    CountryAnimalOutputBundle,
)
from bijux_pollenomics.reporting.adna.country_outputs.publication.geojson import (
    write_country_animal_localities_geojson,
)


def bundle(row: dict[str, object]) -> CountryAnimalOutputBundle:
    return CountryAnimalOutputBundle(
        country="Sweden",
        version="fixture",
        generated_on="2027-01-01",
        sample_rows=(),
        species_rows=(),
        localities=(row,),
        citations=(),
        warnings=(),
        evidence_quality_summary={},
        traceability_summary={},
    )


@pytest.mark.parametrize(
    ("longitude", "latitude"),
    [
        (True, 59),
        (18, False),
        (float("nan"), 59),
        (18, float("inf")),
        (181, 59),
        (18, -91),
        ("18", 59),
    ],
)
def test_invalid_present_coordinates_refuse_publication(
    tmp_path: Path, longitude: object, latitude: object
) -> None:
    output = tmp_path / "country.geojson"
    output.write_text("previous generation", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid coordinates"):
        write_country_animal_localities_geojson(
            output, bundle({"longitude": longitude, "latitude": latitude})
        )
    assert output.read_text(encoding="utf-8") == "previous generation"


def test_missing_coordinate_is_unmapped_and_genuine_zero_is_retained(
    tmp_path: Path,
) -> None:
    output = tmp_path / "country.geojson"
    write_country_animal_localities_geojson(
        output, bundle({"latitude": None, "longitude": 0})
    )
    assert json.loads(output.read_text(encoding="utf-8"))["features"] == []
    keys = [
        "animal_scope",
        "chronology_evidence_class",
        "chronology_precision_posture",
        "coordinate_basis",
        "coordinate_confidence",
        "coordinate_source_artifact_path",
        "coordinate_source_locator",
        "coordinate_supplementary_source",
        "coordinate_support_gap_note",
        "country",
        "country_assignment_confidence",
        "country_assignment_reason",
        "evidence_row_id",
        "feature_id",
        "interpretation_note",
        "locality",
        "paper_doi",
        "paper_title",
        "project_accession",
        "sample_namespace",
        "site_record_id",
        "source_artifact_kind",
        "source_artifact_path",
        "source_locator",
        "source_support_status",
        "source_url",
        "species_common_name",
        "species_latin_name",
        "support_class",
        "time_end_bp",
        "time_label",
        "time_mean_bp",
        "time_start_bp",
    ]
    row: dict[str, object] = dict.fromkeys(keys, "")
    for key in (
        "sample_record_ids",
        "sample_group_ids",
        "project_accessions",
        "source_native_taxon_labels",
        "source_native_tax_ids",
        "source_native_scientific_names",
        "taxon_alignment_statuses",
    ):
        row[key] = []
    row.update(latitude=0, longitude=0, sample_count=0)
    write_country_animal_localities_geojson(output, bundle(row))
    features = json.loads(output.read_text(encoding="utf-8"))["features"]
    assert features[0]["geometry"]["coordinates"] == [0, 0]
