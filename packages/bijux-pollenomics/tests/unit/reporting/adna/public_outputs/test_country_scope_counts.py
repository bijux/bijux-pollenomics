"""Country coverage counters belong to the producer's full species scope."""

from typing import cast

import pytest

from bijux_pollenomics.reporting.adna.public_outputs.country_coverage import (
    _build_country_species_coverage,
)


def test_sample_counts_do_not_cross_species_scope_or_country() -> None:
    species = "Bos taurus"
    samples = [
        {
            "country": "Sweden",
            "species_latin_name": species,
            "animal_scope": "domestic",
            "coordinate_basis": "archive_coordinates",
            "coordinate_confidence": "exact",
            "sample_lineage_path": "lineage",
            "site_evidence_path": "site",
        },
        {
            "country": "Sweden",
            "species_latin_name": species,
            "animal_scope": "wild",
            "coordinate_basis": "named_site_geocoding",
            "coordinate_confidence": "approximate",
            "chronology_provenance_path": "chronology",
            "coordinate_provenance_path": "coordinate",
            "inclusion_status": "sample_context_blocked",
        },
    ]
    payload = {
        "country": "Sweden",
        "sample_rows": samples,
        "species_rows": [
            {
                "country": "Sweden",
                "species_latin_name": species,
                "animal_scope": "domestic",
            },
            {
                "country": "Sweden",
                "species_latin_name": species,
                "animal_scope": "wild",
            },
        ],
    }
    rows = cast(
        list[dict[str, object]], _build_country_species_coverage([payload])["rows"]
    )
    domestic, wild = rows
    assert [row["sample_row_count"] for row in rows] == [1, 1]
    assert (
        domestic["exact_coordinate_sample_count"],
        wild["exact_coordinate_sample_count"],
    ) == (1, 0)
    assert (
        domestic["approximate_coordinate_sample_count"],
        wild["approximate_coordinate_sample_count"],
    ) == (0, 1)
    assert (
        domestic["direct_coordinate_sample_count"],
        wild["direct_coordinate_sample_count"],
    ) == (1, 0)
    assert (
        domestic["geocoded_coordinate_sample_count"],
        wild["geocoded_coordinate_sample_count"],
    ) == (0, 1)
    assert (
        domestic["sample_lineage_backed_sample_count"],
        wild["sample_lineage_backed_sample_count"],
    ) == (1, 0)
    assert (
        domestic["site_evidence_backed_sample_count"],
        wild["site_evidence_backed_sample_count"],
    ) == (1, 0)
    assert (
        domestic["chronology_provenance_backed_sample_count"],
        wild["chronology_provenance_backed_sample_count"],
    ) == (0, 1)
    assert (
        domestic["coordinate_provenance_backed_sample_count"],
        wild["coordinate_provenance_backed_sample_count"],
    ) == (0, 1)
    assert (domestic["unresolved_sample_count"], wild["unresolved_sample_count"]) == (
        0,
        1,
    )


def test_one_scope_keeps_its_sample_total() -> None:
    payload = {
        "country": "Sweden",
        "sample_rows": [
            {
                "country": "Sweden",
                "species_latin_name": "Bos taurus",
                "animal_scope": "domestic",
            }
        ],
        "species_rows": [
            {
                "country": "Sweden",
                "species_latin_name": "Bos taurus",
                "animal_scope": "domestic",
            }
        ],
    }
    rows = cast(
        list[dict[str, object]], _build_country_species_coverage([payload])["rows"]
    )
    assert rows[0]["sample_row_count"] == 1


def test_country_payload_supplies_missing_row_country() -> None:
    row = {"species_latin_name": "Bos taurus", "animal_scope": "domestic"}
    result = _build_country_species_coverage(
        [{"country": "Sweden", "species_rows": [row], "sample_rows": [row]}]
    )
    rows = cast(list[dict[str, object]], result["rows"])
    assert (rows[0]["country"], rows[0]["sample_row_count"]) == ("Sweden", 1)


def test_unmatched_sample_and_duplicate_species_scopes_are_refused() -> None:
    species = {
        "country": "Sweden",
        "species_latin_name": "Bos taurus",
        "animal_scope": "domestic",
    }
    foreign = species | {"country": "Norway"}
    with pytest.raises(ValueError, match="no matching species scope"):
        _build_country_species_coverage(
            [{"country": "Sweden", "species_rows": [species], "sample_rows": [foreign]}]
        )
    with pytest.raises(ValueError, match="missing or duplicated"):
        _build_country_species_coverage(
            [
                {
                    "country": "Sweden",
                    "species_rows": [species, species],
                    "sample_rows": [],
                }
            ]
        )
    payload = {"country": "Sweden", "species_rows": [species], "sample_rows": [species]}
    with pytest.raises(ValueError, match="missing or duplicated"):
        _build_country_species_coverage([payload, payload])
    norway = species | {"country": "Norway"}
    result = _build_country_species_coverage(
        [
            payload,
            {"country": "Norway", "species_rows": [norway], "sample_rows": [norway]},
        ]
    )
    assert len(cast(list[object], result["rows"])) == 2


def test_missing_evidence_is_not_counted_and_invalid_identity_is_refused() -> None:
    species = {
        "country": "Sweden",
        "species_latin_name": "Bos taurus",
        "animal_scope": "domestic",
    }
    sample = species | {"sample_lineage_path": None, "site_evidence_path": None}
    result = _build_country_species_coverage(
        [{"country": "Sweden", "species_rows": [species], "sample_rows": [sample]}]
    )
    row = cast(list[dict[str, object]], result["rows"])[0]
    assert row["sample_lineage_backed_sample_count"] == 0
    assert row["site_evidence_backed_sample_count"] == 0
    for field in ("country", "species_latin_name", "animal_scope"):
        bad = species | {field: None}
        with pytest.raises(ValueError, match="identity is missing"):
            _build_country_species_coverage(
                [{"country": "Sweden", "species_rows": [bad], "sample_rows": []}]
            )
