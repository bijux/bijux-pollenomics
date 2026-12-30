"""Locality identity and source values at the atlas admission boundary."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from bijux_pollenomics.reporting.adna.atlas_evidence_rows import localities


@pytest.mark.parametrize(
    "overrides",
    [
        {"sample_ids": "AB"},
        {"sample_ids": ["A", "A"], "sample_count": 2},
        {"sample_ids": ["A"], "sample_count": 2},
        {"sample_ids": [], "sample_count": True},
        {"nordic_inclusion": "false"},
        {"coordinates": {"latitude": float("nan"), "longitude": 12}},
        {"coordinates": {"latitude": True, "longitude": 12}},
        {"coordinates": {"latitude": 55, "longitude": None}},
    ],
)
def test_malformed_locality_is_not_admitted(overrides: dict[str, object]) -> None:
    with pytest.raises((TypeError, ValueError)):
        localities._parse_locality_summary(overrides)


def test_visibility_is_owned_by_species_and_locality(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    species = [
        SimpleNamespace(latin_name="Canis lupus", slug="wolf"),
        SimpleNamespace(latin_name="Ursus arctos", slug="bear"),
    ]
    payloads = {
        item.slug: json.dumps(
            {
                "localities": [
                    {
                        "identity": {"stable_token": "same"},
                        "species_latin_name": item.latin_name,
                    }
                ]
            }
        ).encode()
        for item in species
    }
    visible = [
        SimpleNamespace(
            species_latin_name="Canis lupus",
            site_record_id="same",
            sample_chronologies=(),
        )
    ]
    monkeypatch.setattr(
        localities, "build_tracked_animal_atlas_evidence_rows", lambda _: visible
    )
    monkeypatch.setattr(localities, "build_species_support_matrix", lambda: species)
    monkeypatch.setattr(localities, "adna_species_dir", lambda _: Path("/source"))
    monkeypatch.setattr(
        localities, "read_point_file", lambda path, _: payloads[path.name]
    )
    rows = localities.load_tracked_animal_mappable_localities(Path("/source"))
    assert [(row.species_latin_name, row.identity.stable_token) for row in rows] == [
        ("Canis lupus", "same")
    ]


def test_duplicate_visible_owner_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    visible = SimpleNamespace(species_latin_name="Canis lupus", site_record_id="same")
    monkeypatch.setattr(
        localities,
        "build_tracked_animal_atlas_evidence_rows",
        lambda _: [visible, visible],
    )
    with pytest.raises(ValueError, match="Duplicate or missing atlas locality owner"):
        localities.load_tracked_animal_mappable_localities(Path("/source"))


def test_missing_visible_owner_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    visible = SimpleNamespace(species_latin_name="Canis lupus", site_record_id="same")
    monkeypatch.setattr(
        localities, "build_tracked_animal_atlas_evidence_rows", lambda _: [visible]
    )
    monkeypatch.setattr(localities, "build_species_support_matrix", list)
    monkeypatch.setattr(localities, "adna_species_dir", lambda _: Path("/source"))
    with pytest.raises(ValueError, match="owners missing from source"):
        localities.load_tracked_animal_mappable_localities(Path("/source"))


@pytest.mark.parametrize("conflicting", [False, True])
def test_duplicate_or_conflicting_source_owner_is_refused(
    monkeypatch: pytest.MonkeyPatch, conflicting: bool
) -> None:
    species = SimpleNamespace(latin_name="Canis lupus", slug="wolf")
    visible = SimpleNamespace(
        species_latin_name="Canis lupus", site_record_id="same", sample_chronologies=()
    )
    row = {"identity": {"stable_token": "same"}, "species_latin_name": "Canis lupus"}
    rows = (
        [row, row]
        if not conflicting
        else [row | {"species_latin_name": "Ursus arctos"}]
    )
    monkeypatch.setattr(
        localities, "build_tracked_animal_atlas_evidence_rows", lambda _: [visible]
    )
    monkeypatch.setattr(localities, "build_species_support_matrix", lambda: [species])
    monkeypatch.setattr(localities, "adna_species_dir", lambda _: Path("/source"))
    monkeypatch.setattr(
        localities,
        "read_point_file",
        lambda *_: json.dumps({"localities": rows}).encode(),
    )
    with pytest.raises(ValueError, match="(Duplicate source|species conflicts)"):
        localities.load_tracked_animal_mappable_localities(Path("/source"))


def test_valid_locality_round_trip_preserves_fields() -> None:
    payload = {
        "identity": {"stable_token": "site"},
        "sample_ids": ["sample-a", "sample-b"],
        "sample_count": 2,
        "nordic_inclusion": True,
        "coordinates": {"latitude": 62.0, "longitude": 15.0},
        "chronology": {},
    }
    row = localities._parse_locality_summary(payload)
    assert row.sample_ids == ("sample-a", "sample-b")
    assert row.sample_count == 2
    assert row.nordic_inclusion is True
    assert (row.coordinates.latitude, row.coordinates.longitude) == (62.0, 15.0)
    assert localities._parse_locality_summary(row.as_dict()) == row
