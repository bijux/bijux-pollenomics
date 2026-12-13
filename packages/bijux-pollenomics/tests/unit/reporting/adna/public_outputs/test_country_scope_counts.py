"""Country coverage counters belong to the producer's full species scope."""

from typing import cast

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
        {"country": "Norway", "species_latin_name": species, "animal_scope": "wild"},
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
