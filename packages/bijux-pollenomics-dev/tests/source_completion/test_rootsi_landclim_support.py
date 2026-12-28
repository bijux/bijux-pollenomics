"""Exercise the complete native roster and the compiled conditional support bound."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.rootsi_landclim_support import (
    delivery,
    source,
)

REPOSITORY = Path(__file__).resolve().parents[4]


def _body(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def test_source_window_and_sequence_ownership() -> None:
    account, request = source.build(REPOSITORY)
    assert account["denominators"] == {
        "nordic_sequence_count": 223,
        "held_metadata_candidates": 79,
        "swedish_model_grids": 26,
        "modeled_windows": 650,
        "eligible_windows": 567,
        "no_pollen_data_windows": 82,
        "invalid_windows": 1,
        "grids_with_candidates": 25,
        "forced_grids": 20,
        "forced_eligible_windows": 422,
        "eligible_windows_with_surviving_singleton": 145,
    }
    grids = {grid["grid_id"]: grid for grid in account["grids"]}
    assert tuple(
        grid for grid, row in grids.items() if row["forced_under_declared_assumption"]
    ) == (
        "779",
        "829",
        "830",
        "832",
        "878",
        "927",
        "929",
        "932",
        "1030",
        "1031",
        "1079",
        "1082",
        "1128",
        "1178",
        "1180",
        "1235",
        "1285",
        "1336",
        "1386",
        "1387",
    )
    assert grids["1434"]["unheld_singleton_countermodel"] == "937075:bjornfjell"
    assert {
        row["source_country"]
        for row in grids["1434"]["listed_sequences"]
        if row["sequence_id"] == "937075:bjornfjell"
    } == {"Norway"}
    assert grids["1436"]["listed_sequences"] == [
        {
            "sequence_id": "937075:MUKK",
            "source_country": "Finland",
            "held_metadata_candidate": False,
        }
    ]
    assert tuple(
        (row["gridId"], row["witness"], len(row["windows"]))
        for row in request["grids"]
        if not row["forced"]
    ) == (
        (831, "937075:Farske", 25),
        (880, "937075:Lindhult", 25),
        (882, "937075:Storsjon", 21),
        (980, "937075:LGLOPPSJ", 24),
        (1434, "937075:bjornfjell", 25),
        (1436, "937075:MUKK", 25),
    )
    assert [
        row["reason"]
        for grid in grids.values()
        for row in grid["windows"]
        if row["status"] == "invalid"
    ] == ["zero_mass"]


def _run_checker(
    checker: Path, request: dict[str, Any]
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(checker)],
        input=_body(request),
        capture_output=True,
        timeout=30,
        check=False,
    )


def test_compiled_rootsi_support_on_published_metadata() -> None:
    configured = os.environ.get("BIJUX_LRA_ROOTSI_LANDCLIM_SUPPORT_CHECKER")
    if not configured:
        pytest.skip("Rootsi LandClim support checker is not configured")
    checker = Path(configured)
    checker_sha = sha256(checker.read_bytes()).hexdigest()
    with TemporaryDirectory(dir=REPOSITORY / "artifacts") as private_directory:
        output = Path(private_directory) / "native-support"
        digest = delivery.publish(REPOSITORY, checker, checker_sha, output)
        report = delivery.verify(REPOSITORY, checker, checker_sha, output, digest)
        assert report["denominators"]["forced_eligible_windows"] == 422
        manifest_file = output / "manifest.json"
        request_file = output / "request.json"
        manifest = json.loads(manifest_file.read_bytes())
        request = json.loads(request_file.read_bytes())
        assert len(request["held"]) == 79
        assert request["forcedGrids"] == 20
        assert request["eligibleWindows"] == 567

        wrong_bound, duplicate_window, wrong_witness = (
            deepcopy(request) for _ in range(3)
        )
        wrong_bound["forcedWindows"] -= 1
        duplicate_window["grids"][0]["windows"][1] = duplicate_window["grids"][0][
            "windows"
        ][0]
        alternate_grid = next(
            row for row in wrong_witness["grids"] if row["gridId"] == 1434
        )
        alternate_grid["witness"] = next(
            key for key in alternate_grid["sites"] if key in request["held"]
        )
        for invalid in (wrong_bound, duplicate_window, wrong_witness):
            assert _run_checker(checker, invalid).returncode != 0

        # Both altered premises admit a valid certificate over their own supplied rosters.
        sweden_only = deepcopy(request)
        sweden_only["grids"] = [
            row for row in sweden_only["grids"] if row["gridId"] != 1436
        ]
        border = next(row for row in sweden_only["grids"] if row["gridId"] == 1434)
        border["sites"].remove("937075:bjornfjell")
        border.update({"forced": True, "witness": border["sites"][0]})
        sweden_only["forcedGrids"] += 1
        sweden_only["eligibleWindows"] -= 25
        sweden_only["forcedWindows"] += 25

        swapped_owner = deepcopy(request)
        finnish_only = next(
            row for row in swapped_owner["grids"] if row["gridId"] == 1436
        )
        finnish_only.update(
            {"sites": ["937075:UNRELATED"], "witness": "937075:UNRELATED"}
        )
        for invalid in (sweden_only, swapped_owner):
            result = _run_checker(checker, invalid)
            assert (result.returncode, result.stdout) == (
                0,
                b"rootsi-landclim-support-accepted\n",
            )
            altered_request = _body(invalid)
            request_file.write_bytes(altered_request)
            manifest["members"]["request.json"] = sha256(altered_request).hexdigest()
            altered_manifest = _body(manifest)
            manifest_file.write_bytes(altered_manifest)
            with pytest.raises(ValueError, match="exact source replay"):
                delivery.verify(
                    REPOSITORY,
                    checker,
                    checker_sha,
                    output,
                    sha256(altered_manifest).hexdigest(),
                )
