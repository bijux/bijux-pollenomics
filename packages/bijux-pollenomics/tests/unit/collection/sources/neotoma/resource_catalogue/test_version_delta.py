"""Retain cross-epoch native ambiguity in Neotoma source comparisons."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.resource_catalogue import (
    version_delta,
)

ROOT = Path(__file__).resolve().parents[8]
ARCHIVE = ROOT / "data/neotoma/source-resources"
MANIFEST = "d34559cf88a41c45deadcb4e3def5a5fdf765d51092063bd29d033615cdaeaff"


def payloads(
    left: list[dict[str, Any]], right: list[dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    current = {
        "data": [
            {
                "site": {
                    "geography": None,
                    "collectionunit": {
                        "dataset": {"samples": left},
                        "chronologies": [{"chronology": {"chronologyid": 8}}],
                    },
                }
            }
        ]
    }
    frozen = {
        "data": [
            {
                "download": {
                    "data": {"dataset": {"site": {}}, "samples": right},
                    "chronologies": {
                        "chronologies": [{"chronology": {"chronologyid": 9}}]
                    },
                }
            }
        ]
    }
    return current, frozen


def test_equal_totals_do_not_imply_sample_correspondence() -> None:
    current, frozen = payloads(
        [{"sampleid": 1, "datum": [{"taxonid": 7, "units": "NISP"}]}],
        [{"sampleid": 2, "datum": [{"units": "NISP"}]}],
    )
    result = version_delta.compare_payloads(current, frozen)
    assert result["sample_count"] == {"current": 1, "doi_frozen": 1}
    assert result["sample_ids"] == {
        "both_reported_ids": [],
        "current_only_ids": [1],
        "frozen_only_ids": [2],
    }
    assert (
        result["observations"]["cross_epoch_datum_correspondence"]
        == "reported_id_comparisons_only; physical correspondence unresolved"
    )
    assert result["observations"]["doi_frozen"]["taxon_id_counts"]["missing"] == 1
    assert result["geography"] == {
        "current": {"present": True, "value": None},
        "doi_frozen": {"present": False},
    }


def test_overlapping_ids_keep_type_and_presence_differences() -> None:
    current, frozen = payloads(
        [{"sampleid": 4, "depth": 1, "thickness": None, "datum": []}],
        [{"sampleid": 4, "depth": 1.0, "datum": []}],
    )
    result = version_delta.compare_payloads(current, frozen)
    fields = result["overlapping_id_fields"][0]["changed_fields"]
    assert fields["depth"]["current"]["value"] == 1
    assert fields["depth"]["doi_frozen"]["value"] == 1.0
    assert fields["thickness"] == {
        "current": {"present": True, "value": None},
        "doi_frozen": {"present": False},
    }
    assert result["sample_ids"]["both_reported_ids"] == [4]


def test_reordered_rosters_and_changed_units_remain_distinct() -> None:
    left = [
        {"sampleid": 1, "datum": [{"units": "NISP"}]},
        {"sampleid": 2, "datum": [{"units": None}, {}]},
    ]
    right = [{"sampleid": 3, "datum": [{"units": "percent"}]}]
    current, frozen = payloads(left, right)
    first = version_delta.compare_payloads(current, frozen)
    second = version_delta.compare_payloads(*payloads(list(reversed(left)), right))
    assert first == second
    assert first["observations"]["current"]["unit_counts"] == {
        "literal:NISP": 1,
        "missing": 1,
        "null": 1,
    }
    assert first["observations"]["doi_frozen"]["unit_counts"] == {"literal:percent": 1}


def test_same_reported_id_is_not_changed_by_reordered_ages() -> None:
    ages = [{"chronologyid": 8, "age": 5}, {"chronologyid": 9, "age": 6}]
    current, frozen = payloads(
        [{"sampleid": 4, "depth": 1, "ages": ages, "datum": []}],
        [
            {
                "sampleid": 4,
                "depth": 1,
                "ages": deepcopy(list(reversed(ages))),
                "datum": [],
            }
        ],
    )
    result = version_delta.compare_payloads(current, frozen)
    assert result["overlapping_id_fields"][0]["reported_id"] == 4
    assert result["overlapping_id_fields"][0]["changed_fields"] == {}
    frozen["data"][0]["download"]["data"]["samples"][0]["ages"][0]["age"] = 7
    result = version_delta.compare_payloads(current, frozen)
    assert "ages" in result["overlapping_id_fields"][0]["changed_fields"]


def test_same_reported_datum_id_compares_values_and_qualifies_duplicates() -> None:
    current, frozen = payloads(
        [
            {
                "sampleid": 4,
                "datum": [
                    {"taxonid": 7, "element": "pollen", "value": 1, "units": "NISP"},
                    {"taxonid": 8, "value": 3},
                    {"taxonid": 8, "value": 4},
                    {"value": 2},
                ],
            }
        ],
        [
            {
                "sampleid": 4,
                "datum": [
                    {"taxonid": 7, "element": "pollen", "value": 2, "units": "percent"},
                    {"taxonid": 8, "value": 3},
                    {"taxonid": None, "value": 2},
                ],
            }
        ],
    )
    result = version_delta.compare_payloads(current, frozen)
    datums = result["overlapping_id_fields"][0]["datum_ids"]
    assert datums["overlapping_ids"][0]["reported_identity"]["taxonid"] == 7
    assert set(datums["overlapping_ids"][0]["changed_fields"]) == {"value", "units"}
    assert datums["ambiguous_ids"][0]["taxonid"] == 8
    assert datums["unresolved_taxon_ids"]["current"]["missing_taxon_id"] == 1
    assert datums["unresolved_taxon_ids"]["doi_frozen"]["null_taxon_id"] == 1


def test_ambiguous_datum_occurrences_keep_multiplicity_without_pairing() -> None:
    first = {"taxonid": 7, "element": "pollen", "value": 1, "units": "NISP"}
    second = {"taxonid": 7, "element": "pollen", "value": 1, "units": None}
    left = [{"sampleid": 4, "datum": [first, first, second]}]
    right = [{"sampleid": 4, "datum": [first, second]}]
    result = version_delta.compare_payloads(*payloads(left, right))
    datums = result["overlapping_id_fields"][0]["datum_ids"]
    [group] = datums["ambiguous_occurrences"]
    assert group["current_count"] == 3 and group["doi_frozen_count"] == 2
    assert len(group["current_occurrences"]) == 3
    assert (
        group["current_occurrences"].count(
            {
                "value": {"present": True, "value": 1},
                "units": {"present": True, "value": "NISP"},
            }
        )
        == 2
    )
    assert datums["overlapping_ids"] == []
    assert (
        datums
        == version_delta.compare_payloads(
            *payloads(
                [{"sampleid": 4, "datum": list(reversed(left[0]["datum"]))}], right
            )
        )["overlapping_id_fields"][0]["datum_ids"]
    )


def test_missing_and_null_datum_rosters_are_not_empty_observations() -> None:
    current, frozen = payloads(
        [{"sampleid": 1}, {"sampleid": 2, "datum": None}],
        [{"sampleid": 1, "datum": []}, {"sampleid": 2, "datum": [{"units": "NISP"}]}],
    )
    result = version_delta.compare_payloads(current, frozen)
    assert result["observations"]["current"]["datum_roster_counts"] == {
        "reported": 0,
        "missing": 1,
        "null": 1,
    }
    fields = result["overlapping_id_fields"]
    assert fields[0]["changed_fields"]["datum_count"] == {
        "current": {"present": False},
        "doi_frozen": {"present": True, "value": 0},
    }
    assert fields[1]["changed_fields"]["datum_count"] == {
        "current": {"present": True, "value": None},
        "doi_frozen": {"present": True, "value": 1},
    }


def test_duplicate_and_unknown_sample_ids_are_not_paired() -> None:
    current, frozen = payloads(
        [{"sampleid": 1, "datum": []}, {"sampleid": 1, "datum": []}], []
    )
    with pytest.raises(ValueError, match="Duplicate native sample"):
        version_delta.compare_payloads(current, frozen)
    current, frozen = payloads([{"sampleid": None, "datum": []}, {"datum": []}], [])
    result = version_delta.compare_payloads(current, frozen)
    assert result["sample_identity_unresolved"]["current"] == {"missing": 1, "null": 1}
    assert result["sample_ids"]["current_only_ids"] == []


def test_dataset_twelve_retained_versions() -> None:
    result = version_delta.compare_archive_versions(
        ARCHIVE, expected_manifest_sha256=MANIFEST, dataset_id=12
    )
    assert result["sample_count"] == {"current": 135, "doi_frozen": 135}
    assert len(result["sample_ids"]["current_only_ids"]) == 135
    assert len(result["sample_ids"]["frozen_only_ids"]) == 135
    assert not result["sample_ids"]["both_reported_ids"]
    assert result["chronology_ids"] == {
        "both_reported_ids": [],
        "current_only_ids": [25791, 25792],
        "frozen_only_ids": [5],
    }
    assert result["observations"]["current"]["taxon_id_counts"]["reported"] == 2580
    assert result["observations"]["doi_frozen"]["taxon_id_counts"]["missing"] == 2580
    assert (
        result["sources"]["current"]["body_sha256"]
        == "1ee29a8fbea4dc45bf39601f641bbe1acbd8a07bbc5906e1aded7fe28040624b"
    )
    assert (
        result["sources"]["doi_frozen"]["body_sha256"]
        == "4dba94f8656afc1723843c00975a76b866291e3f36801704188c8c847654b633"
    )


def test_multiple_native_dataset_rows_are_refused() -> None:
    current, frozen = payloads([], [])
    current["data"].append(deepcopy(current["data"][0]))
    with pytest.raises(ValueError, match="exactly one native dataset"):
        version_delta.compare_payloads(current, frozen)


def test_source_pair_with_changed_owner_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    current, frozen = payloads([], [])
    common = {
        "dataset_id": 12,
        "site_id": 12,
        "collection_unit_id": 12,
        "parser_profile": "current_native_hierarchy.v1",
        "native_payload": current,
    }
    other = {
        **deepcopy(common),
        "site_id": 13,
        "parser_profile": "doi_frozen_dataset_wrapper.v1",
        "native_payload": frozen,
    }

    def read(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return common if kwargs["version"] == "current" else other

    monkeypatch.setattr(version_delta, "read_neotoma_source_archive_resource", read)
    with pytest.raises(ValueError, match="owner differs"):
        version_delta.compare_archive_versions(
            Path("."), expected_manifest_sha256="0" * 64, dataset_id=12
        )


def test_overlapping_chronology_control_ids_preserve_field_differences() -> None:
    current, frozen = payloads([], [])
    left = current["data"][0]["site"]["collectionunit"]["chronologies"][0]["chronology"]
    right = frozen["data"][0]["download"]["chronologies"]["chronologies"][0][
        "chronology"
    ]
    left.update(
        {
            "chronologyid": 8,
            "chronology": {"isdefault": True},
            "chroncontrols": [
                {
                    "chroncontrolid": 1,
                    "geochron": {"reservoir": None, "geochronage": 5},
                },
                {"chroncontrolid": 2, "chroncontrolage": 10},
            ],
        }
    )
    right.update(
        {
            "chronologyid": 8,
            "chronology": {"isdefault": False},
            "chroncontrols": [
                {"chroncontrolid": 2, "chroncontrolage": 10},
                {"chroncontrolid": 1, "geochron": {"geochronage": 5}},
            ],
        }
    )
    row = version_delta.compare_payloads(current, frozen)[
        "overlapping_chronology_fields"
    ][0]
    assert row["reported_id"] == 8
    assert row["changed_fields"]["chronology"]["object_fields"]["isdefault"] == {
        "current": {"present": True, "value": True},
        "doi_frozen": {"present": True, "value": False},
    }
    controls = row["control_ids"]
    assert [c["reported_id"] for c in controls["overlapping_ids"]] == [1, 2]
    assert controls["overlapping_ids"][0]["changed_fields"]["geochron"][
        "object_fields"
    ]["reservoir"] == {
        "current": {"present": True, "value": None},
        "doi_frozen": {"present": False},
    }
    assert controls["overlapping_ids"][1]["changed_fields"] == {}
    right["chroncontrols"].append(deepcopy(right["chroncontrols"][1]))
    controls = version_delta.compare_payloads(current, frozen)[
        "overlapping_chronology_fields"
    ][0]["control_ids"]
    assert controls["ambiguous_ids"] == [1]
    assert [c["reported_id"] for c in controls["overlapping_ids"]] == [2]


def test_chronology_unavailable_controls_and_unknown_identities() -> None:
    current, frozen = payloads([], [])
    left = current["data"][0]["site"]["collectionunit"]["chronologies"][0]["chronology"]
    right = frozen["data"][0]["download"]["chronologies"]["chronologies"][0][
        "chronology"
    ]
    right["chronologyid"] = 8
    left["chroncontrols"] = None
    result = version_delta.compare_payloads(current, frozen)[
        "overlapping_chronology_fields"
    ][0]["control_ids"]
    assert result == {
        "status": "roster_unavailable",
        "current": {"present": True, "value": None},
        "doi_frozen": {"present": False},
    }
    left["chroncontrols"] = [{}, {"chroncontrolid": None}, {"chroncontrolid": 3}]
    right["chroncontrols"] = []
    result = version_delta.compare_payloads(current, frozen)[
        "overlapping_chronology_fields"
    ][0]["control_ids"]
    assert result["unresolved_ids"]["current"] == {"missing": 1, "null": 1}
    assert result["current_only_ids"] == [3]
    left["chroncontrols"] = [{"chroncontrolid": True}]
    with pytest.raises(ValueError, match="control ID"):
        version_delta.compare_payloads(current, frozen)


def test_frozen_null_wrapper_is_unresolved_and_not_an_id() -> None:
    """Preserve null wrappers separately from missing or null chronology IDs."""
    current, frozen = payloads([], [])
    entries = frozen["data"][0]["download"]["chronologies"]["chronologies"]
    entries.extend(
        [
            {"chronology": None},
            {"chronology": {"chronologyid": None}},
            {"chronology": {}},
        ]
    )
    result = version_delta.compare_payloads(current, frozen)
    assert result["chronology_identity_unresolved"]["doi_frozen"] == {
        "missing": 1,
        "null": 1,
        "null_wrapper": 1,
    }
    assert result["chronology_ids"]["frozen_only_ids"] == [9]
    entries.reverse()
    assert version_delta.compare_payloads(current, frozen) == result


@pytest.mark.parametrize("bad", [{}, {"chronology": []}, {"chronology": False}, None])
def test_frozen_malformed_chronology_wrappers_are_refused(bad: object) -> None:
    current, frozen = payloads([], [])
    frozen["data"][0]["download"]["chronologies"]["chronologies"].append(bad)
    with pytest.raises(ValueError, match="chronology entry"):
        version_delta.compare_payloads(current, frozen)


def test_frozen_duplicate_id_and_current_null_wrapper_are_refused() -> None:
    current, frozen = payloads([], [])
    entries = frozen["data"][0]["download"]["chronologies"]["chronologies"]
    entries.extend([{"chronology": None}, {"chronology": {"chronologyid": 9}}])
    with pytest.raises(ValueError, match="duplicate native chronology"):
        version_delta.compare_payloads(current, frozen)
    current, frozen = payloads([], [])
    current["data"][0]["site"]["collectionunit"]["chronologies"].append(
        {"chronology": None}
    )
    with pytest.raises(ValueError, match="chronology entry"):
        version_delta.compare_payloads(current, frozen)
