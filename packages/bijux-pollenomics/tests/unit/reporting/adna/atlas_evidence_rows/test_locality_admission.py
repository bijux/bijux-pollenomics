"""Locality identity and source values at the atlas admission boundary."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna import AdnaChronology
from bijux_pollenomics.adna.domain.models.localities import AdnaSampleChronologySupport
from bijux_pollenomics.adna.governance.atlas_candidates.row_factory import (
    _build_evidence_row,
)
from bijux_pollenomics.adna.governance.atlas_candidates.sample_chronologies import (
    _resolve_sample_chronologies,
)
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
                        "sample_ids": ["sample-a"],
                        "sample_count": 1,
                        "coordinates": {"latitude": 62.0, "longitude": 15.0},
                        "nordic_inclusion": True,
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
            sample_ids=("sample-a",),
            sample_count=1,
            latitude=62.0,
            longitude=15.0,
            nordic_inclusion=True,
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
    visible[0].sample_ids = ("different-sample",)
    with pytest.raises(ValueError, match="evidence conflicts with visible owner"):
        localities.load_tracked_animal_mappable_localities(Path("/source"))
    visible[0].sample_ids = ("sample-a",)
    visible[0].latitude = 56.0
    with pytest.raises(ValueError, match="evidence conflicts with visible owner"):
        localities.load_tracked_animal_mappable_localities(Path("/source"))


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
    visible.sample_ids = ()
    visible.sample_count = 0
    visible.nordic_inclusion = False
    visible.latitude = visible.longitude = None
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


@pytest.mark.parametrize(
    "overrides",
    [
        {"nordic_inclusion": "false"},
        {"coordinates": {"latitude": float("nan"), "longitude": 15.0}},
    ],
)
def test_actual_atlas_row_producer_rejects_malformed_locality(
    overrides: dict[str, object],
) -> None:
    chronology = AdnaChronology("10 BP", 10, 10, 10).as_dict()
    locality = {
        "sample_ids": ["sample-a"],
        "sample_count": 1,
        "coordinates": {"latitude": 62.0, "longitude": 15.0},
        "chronology": {},
    } | overrides
    with pytest.raises((TypeError, ValueError)):
        _build_evidence_row(
            species_slug="wolf",
            locality=locality,
            site_identity={},
            coordinates={},
            provenance={},
            site_evidence={},
            citation={},
            review={},
            animal_scope="test",
            project_accessions=(),
            primary_project_accession="",
            site_record_id="site",
            latitude=62.0,
            longitude=15.0,
            sample_rows=({"master_id": "sample-a", "chronology": chronology},),
        )


def test_sample_owner_rejects_unsubstantiated_refusal_removal() -> None:
    refused = AdnaChronology("10 BP", 10, 10, 10, refusal_reason_code="source_refused")
    source = {"master_id": "sample-a", "chronology": refused.as_dict()}
    support = AdnaSampleChronologySupport.from_sample_payload(source).as_dict()
    locality = {
        "sample_ids": ["sample-a"],
        "sample_count": 1,
        "sample_chronologies": [support],
    }
    assert (
        _resolve_sample_chronologies(locality, (source,))[
            0
        ].chronology.refusal_reason_code
        == "source_refused"
    )
    forged_chronology = refused.as_dict() | {"refusal_reason_code": ""}
    forged = support | {"chronology": forged_chronology}
    with pytest.raises(ValueError, match="exact matched original"):
        _resolve_sample_chronologies(
            locality | {"sample_chronologies": [forged]}, (source,)
        )
