"""Atlas candidate evidence-accountability tests."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.governance.audit_catalogs.atlas_accountability import (
    build_animal_atlas_candidate_accountability,
)
from bijux_pollenomics.adna.governance.audit_catalogs.rendering import (
    render_animal_atlas_candidate_accountability_markdown,
)

pytestmark = pytest.mark.generated_artifacts


def test_atlas_candidates_retain_complete_evidence_accountability(
    catalog_data_root: Path,
) -> None:
    accountability = build_animal_atlas_candidate_accountability(catalog_data_root)
    markdown = render_animal_atlas_candidate_accountability_markdown(accountability)

    assert accountability["candidate_row_count"] == len(accountability["rows"]) > 0
    assert accountability["passed_row_count"] == accountability["candidate_row_count"]
    assert not accountability["member_refusals"]
    assert accountability["overall_ok"]
    assert all(row["fully_accountable"] for row in accountability["rows"])
    assert {
        (row["site_record_id"], tuple(row["sample_record_ids"]))
        for row in accountability["rows"]
        if row["project_accession"] == "PRJEB30282"
    } == {
        (
            "sus_scrofa_domesticus:locality:prjeb30282:bunds:denmark",
            ("sus_scrofa_domesticus:sample:prjeb30282:samea5160867",),
        ),
        (
            "sus_scrofa_domesticus:locality:prjeb30282:trelleborg:denmark",
            ("sus_scrofa_domesticus:sample:prjeb30282:samea5160868",),
        ),
    }
    assert "Overall ok: `true`" in markdown


def _sample(token: str, *, site: str = "locality") -> dict[str, object]:
    return {
        "identity": {"stable_token": token},
        "master_id": token,
        "species_latin_name": "Bos taurus",
        "locality_identity": {"stable_token": site},
        "project_accession": "PRJEB123",
        "sample_lineage_path": "samples.tsv",
        "sample_lineage_locator": "row8",
        "chronology_provenance_path": "dates.tsv",
        "chronology_provenance_locator": "row2",
    }


def _sample_inventory(root: Path, samples: list[dict[str, object]]) -> None:
    path = root / "adna/species/bos_taurus/normalized/sample_records.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"samples": samples}))


def test_accountability_requires_each_declared_member(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna.governance import atlas_candidates

    row = SimpleNamespace(
        evidence_row_id="atlas:1",
        sample_record_ids=("a", "b"),
        site_record_id="locality",
        species_latin_name="Bos taurus",
        primary_project_accession="PRJEB123",
        project_accessions=("PRJEB123",),
        source_artifact_path="site.txt",
        source_locator="line5",
        coordinate_source_artifact_path="places.txt",
        coordinate_source_locator="line1",
        sample_chronologies=tuple(
            SimpleNamespace(
                sample_id=sample_id,
                provenance_path="dates.tsv",
                provenance_locator="row2",
            )
            for sample_id in ("a", "b")
        ),
    )
    monkeypatch.setattr(
        atlas_candidates, "build_tracked_animal_atlas_evidence_rows", lambda _: (row,)
    )
    first, second = _sample("a"), _sample("b")
    _sample_inventory(tmp_path, [first])
    partial = build_animal_atlas_candidate_accountability(tmp_path)
    assert not partial["overall_ok"]
    assert partial["member_refusals"] == [
        {
            "evidence_row_id": "atlas:1",
            "sample_record_id": "b",
            "reason": "missing_sample",
        }
    ]
    assert "missing_sample" in render_animal_atlas_candidate_accountability_markdown(
        partial
    )

    _sample_inventory(tmp_path, [first, _sample("b", site="foreign")])
    wrong = build_animal_atlas_candidate_accountability(tmp_path)
    assert not wrong["overall_ok"]
    assert wrong["member_refusals"] == [
        {
            "evidence_row_id": "atlas:1",
            "sample_record_id": "b",
            "reason": "conflicting_sample_owner",
        }
    ]

    _sample_inventory(tmp_path, [first, {**second, "sample_lineage_path": None}])
    unbound = build_animal_atlas_candidate_accountability(tmp_path)
    assert not unbound["overall_ok"]
    assert unbound["member_refusals"] == [
        {
            "evidence_row_id": "atlas:1",
            "sample_record_id": "b",
            "reason": "missing_sample_lineage",
        }
    ]

    _sample_inventory(
        tmp_path, [first, {**second, "chronology_provenance_locator": "row7"}]
    )
    wrong_chronology = build_animal_atlas_candidate_accountability(tmp_path)
    assert not wrong_chronology["overall_ok"]
    assert wrong_chronology["member_refusals"] == [
        {
            "evidence_row_id": "atlas:1",
            "sample_record_id": "b",
            "reason": "conflicting_sample_chronology",
        }
    ]

    _sample_inventory(tmp_path, [first, {**second, "master_id": "  "}])
    blank_owner = build_animal_atlas_candidate_accountability(tmp_path)
    assert not blank_owner["overall_ok"]
    assert blank_owner["member_refusals"] == [
        {
            "evidence_row_id": "atlas:1",
            "sample_record_id": "b",
            "reason": "missing_sample_chronology",
        }
    ]

    _sample_inventory(tmp_path, [first, {**second, "master_id": "a"}])
    duplicated_support = build_animal_atlas_candidate_accountability(tmp_path)
    assert not duplicated_support["overall_ok"]
    assert {
        member["sample_record_id"] for member in duplicated_support["member_refusals"]
    } == {"a", "b"}

    _sample_inventory(tmp_path, [first, second])
    complete = build_animal_atlas_candidate_accountability(tmp_path)
    assert complete["overall_ok"]
    supports = row.sample_chronologies
    row.sample_chronologies += (
        SimpleNamespace(
            sample_id="foreign",
            provenance_path="dates.tsv",
            provenance_locator="foreign-row",
        ),
    )
    for members in (row.sample_chronologies, tuple(reversed(row.sample_chronologies))):
        row.sample_chronologies = members
        with pytest.raises(ValueError, match="foreign chronology owner.*foreign"):
            build_animal_atlas_candidate_accountability(tmp_path)
    row.sample_chronologies = supports
    _sample_inventory(tmp_path, [second, first])
    assert build_animal_atlas_candidate_accountability(tmp_path) == complete

    for duplicate in (second, _sample("b", site="foreign")):
        for samples in ([second, duplicate], [duplicate, second]):
            _sample_inventory(tmp_path, samples)
            with pytest.raises(ValueError, match="Duplicate canonical sample identity"):
                build_animal_atlas_candidate_accountability(tmp_path)
    _sample_inventory(tmp_path, [first, {"identity": {"stable_token": None}}])
    with pytest.raises(ValueError, match="Missing canonical sample identity"):
        build_animal_atlas_candidate_accountability(tmp_path)


def test_atlas_source_readers_distinguish_duplicate_provenance_and_secondary_roles(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.adna.governance.atlas_candidates import source_records

    def write(relative: str, payload: object) -> None:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))

    first = {"project_accession": "PRJEB123", "site_label": "Locality", "latitude": 62}
    write(
        "normalized/coordinate_provenance.json",
        {"coordinate_provenance": [first, first]},
    )
    assert source_records._load_coordinate_provenance_lookup(tmp_path) == {
        ("PRJEB123", "Locality"): first
    }
    write(
        "normalized/coordinate_provenance.json",
        {"coordinate_provenance": [first, {**first, "latitude": 56}]},
    )
    with pytest.raises(ValueError, match="Conflicting animal locality provenance"):
        source_records._load_coordinate_provenance_lookup(tmp_path)

    accepted = {"project_accession": "PRJEB123", "support_class": "accepted_primary"}
    write(
        "review/species_review.json",
        {
            "accepted_projects": [accepted],
            "nordic_unmapped_leads": [{**accepted, "support_class": "secondary_lead"}],
        },
    )
    assert (
        source_records._load_review_lookup(tmp_path)["PRJEB123"]["support_class"]
        == "accepted_primary"
    )

    write("normalized/sample_records.json", {"samples": [_sample("a"), None]})
    with pytest.raises(ValueError, match="entry to be an object"):
        source_records._load_sample_rows(tmp_path)

    write(
        "normalized/sample_records.json",
        {"samples": [{"identity": {"stable_token": None}}]},
    )
    with pytest.raises(ValueError, match="invalid canonical identity"):
        source_records._load_sample_rows(tmp_path)
    write("normalized/sample_records.json", {"samples": [_sample("a"), _sample("a")]})
    with pytest.raises(ValueError, match="Duplicate animal atlas sample identity"):
        source_records._load_sample_rows(tmp_path)
