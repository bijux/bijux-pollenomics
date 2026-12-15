"""Check source-bound Neotoma roster partitions with the compiled Lean checker."""

import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.resource_catalogue import (
    compare_archive_versions,
)

ROOT = Path(__file__).resolve().parents[4]
MANIFEST = "d34559cf88a41c45deadcb4e3def5a5fdf765d51092063bd29d033615cdaeaff"


def checker(path: str | None) -> Path:
    if path is None:
        pytest.skip("Compiled native roster delta checker was not selected")
    return Path(path)


def test_retained_version_rosters_are_checked() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_NEOTOMA_ROSTER_DELTA_CHECKER"))
    result = compare_archive_versions(
        ROOT / "data/neotoma/source-resources",
        expected_manifest_sha256=MANIFEST,
        dataset_id=12,
        checker=binary,
    )
    assert result["formal_roster_partition_checked"] is True
    assert result["sample_count"] == {"current": 135, "doi_frozen": 135}
    assert len(result["sample_ids"]["current_only_ids"]) == 135
    assert len(result["sample_ids"]["frozen_only_ids"]) == 135
    assert result["sample_ids"]["both_reported_ids"] == []
    assert result["chronology_ids"]["current_only_ids"] == [25791, 25792]


def test_checker_refuses_missing_forged_and_duplicate_ids() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_NEOTOMA_ROSTER_DELTA_CHECKER"))
    roster: dict[str, Any] = {
        "current": [1, 2],
        "frozen": [2, 3],
        "both": [2],
        "currentOnly": [1],
        "frozenOnly": [3],
    }

    def run(value: dict[str, Any]) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [binary],
            input=json.dumps({"rosters": [value]}).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )

    valid = run(roster)
    assert (valid.returncode, valid.stdout) == (0, b"native-roster-delta-accepted\n")
    mutations: tuple[dict[str, Any], ...] = (
        {"currentOnly": []},
        {"both": [1, 2]},
        {"current": [1, 1, 2]},
        {"frozenOnly": []},
    )
    for mutation in mutations:
        invalid = run({**roster, **mutation})
        assert invalid.returncode != 0
        assert invalid.stdout == b"rejected\n"


def test_retained_chronology_control_rosters_are_checked() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_NEOTOMA_ROSTER_DELTA_CHECKER"))
    result = compare_archive_versions(
        ROOT / "data/neotoma/source-resources",
        expected_manifest_sha256=MANIFEST,
        dataset_id=21790,
        checker=binary,
    )
    assert result["formal_roster_partition_checked"] is True
    assert result["chronology_ids"]["both_reported_ids"] == [12503, 12504]
    controls = [row["control_ids"] for row in result["overlapping_chronology_fields"]]
    assert [len(row["overlapping_ids"]) for row in controls] == [6, 7]
    assert all(row["ambiguous_ids"] == [] for row in controls)
    assert [
        sum(bool(c["changed_fields"]) for c in row["overlapping_ids"])
        for row in controls
    ] == [6, 7]
    assert (
        result["sources"]["current"]["body_sha256"]
        == "f5308ff526fdc375edc3a2605ca7092bea12ddd697dcdba8e7f8dec86f20d174"
    )
    assert (
        result["sources"]["doi_frozen"]["body_sha256"]
        == "659c19153b3f71a61a7dbcdab0817b7407e5a01b5b8a29512b1f042e98580516"
    )


def test_checker_refuses_forged_chronology_control_partition() -> None:
    from bijux_pollenomics.collection.sources.neotoma.resource_catalogue import (
        version_delta,
    )

    binary = checker(os.environ.get("BIJUX_LRA_NEOTOMA_ROSTER_DELTA_CHECKER"))
    current: dict[str, Any] = {
        "data": [
            {
                "site": {
                    "collectionunit": {
                        "dataset": {"samples": []},
                        "chronologies": [
                            {
                                "chronology": {
                                    "chronologyid": 8,
                                    "chroncontrols": [{"chroncontrolid": 1}],
                                }
                            }
                        ],
                    }
                }
            }
        ]
    }
    frozen: dict[str, Any] = {
        "data": [
            {
                "download": {
                    "data": {"dataset": {"site": {}}, "samples": []},
                    "chronologies": {
                        "chronologies": [
                            {
                                "chronology": {
                                    "chronologyid": 8,
                                    "chroncontrols": [{"chroncontrolid": 1}],
                                }
                            }
                        ]
                    },
                }
            }
        ]
    }
    result = version_delta.compare_payloads(current, frozen)
    version_delta._check_reported_rosters(current, frozen, result, binary)
    result["overlapping_chronology_fields"][0]["control_ids"]["overlapping_ids"] = []
    with pytest.raises(ValueError, match="checker refused"):
        version_delta._check_reported_rosters(current, frozen, result, binary)
    for mutation in ("missing-chronology", "unavailable", "ambiguous"):
        forged = version_delta.compare_payloads(current, frozen)
        if mutation == "missing-chronology":
            forged["overlapping_chronology_fields"] = []
        elif mutation == "unavailable":
            forged["overlapping_chronology_fields"][0]["control_ids"]["status"] = (
                "roster_unavailable"
            )
        else:
            forged["overlapping_chronology_fields"][0]["control_ids"][
                "ambiguous_ids"
            ] = [1]
        with pytest.raises(ValueError, match="differ"):
            version_delta._check_reported_rosters(current, frozen, forged, binary)
