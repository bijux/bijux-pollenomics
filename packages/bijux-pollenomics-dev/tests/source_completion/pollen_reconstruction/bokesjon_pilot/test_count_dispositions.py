"""Exercise native occurrence custody at the maintained two-taxon count reader."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.count_dispositions import (
    validate_window_counts,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa.native import (
    audit_native_window,
)


def _datum(taxon: int, name: str, amount: object, unit: str = "NISP") -> dict[str, Any]:
    return {
        "taxonid": taxon,
        "variablename": name,
        "value": amount,
        "units": unit,
        "element": "pollen",
        "elementtype": "pollen",
        "context": None,
    }


def _source() -> tuple[bytes, dict[str, Any], dict[str, Any]]:
    def sample(identity: int, points: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "sampleid": identity,
            "analysisunitid": 40 + identity,
            "depth": 4,
            "ages": [
                {
                    "chronologyid": 4,
                    "agetype": "Calibrated radiocarbon years BP",
                    "age": 3000,
                }
            ],
            "datum": points,
        }

    source = {
        "rows": [
            {
                "site": {
                    "siteid": 1,
                    "dataset": {"datasetid": 2},
                    "collectionunit": {
                        "collectionunitid": 3,
                        "chronologies": [
                            {
                                "chronology": {
                                    "chronologyid": 4,
                                    "chronology": {
                                        "modelagetype": "Calibrated radiocarbon years BP"
                                    },
                                }
                            }
                        ],
                        "dataset": {
                            "datasetid": 2,
                            "samples": [
                                sample(
                                    5,
                                    [
                                        _datum(29, "Betula", 0),
                                        _datum(8, "Corylus", 6),
                                        _datum(11, "Picea", "original-fraction"),
                                        _datum(12, "Alnus", 200, "concentration"),
                                    ],
                                ),
                                sample(
                                    6,
                                    [
                                        _datum(29, "Betula", 6),
                                        _datum(8, "Corylus", 0),
                                        _datum(310, "Ulmus", 7),
                                    ],
                                ),
                            ],
                        },
                    },
                }
            }
        ]
    }
    raw = (
        json.dumps(source)
        .encode()
        .replace(b'"original-fraction"', b"7.00000000000000000000001")
    )
    native = json.loads(raw)
    audit = audit_native_window(
        native, dataset_id=2, collection_unit_id=3, chronology_id=4, window=(2700, 3200)
    )
    return raw, native, audit


def test_source_count_dispositions_keep_measured_zero_omissions_and_units() -> None:
    raw, _, audit = _source()
    actual = validate_window_counts(raw, audit)
    assert actual.counts_by_sample == {5: {"Betula": 0}, 6: {"Betula": 6, "Ulmus": 7}}
    assert len({row.identity for row in actual.observations}) == 7
    result = actual.summary()
    assert {
        (row["sample_id"], row["analysis_unit_id"])
        for row in result["occurrence_dispositions"]
    } == {(5, 45), (6, 46)}
    assert result["observation_dispositions"] == {
        "excluded": 2,
        "included": 3,
        "unresolved": 2,
    }
    assert result["represented_values_by_exact_unit"]["concentration"] == {
        "unresolved": "200"
    }
    assert result["represented_values_by_exact_unit"]["NISP"]["included"] == "13"
    assert result["unavailable_panel_cells"] == [
        {
            "sample_id": 5,
            "analysis_unit_id": 45,
            "native_taxon_id": 310,
            "native_label": "Ulmus",
            "status": "omitted_source_cell",
        }
    ]
    measured_zero = next(
        row
        for row in result["occurrence_dispositions"]
        if row["sample_id"] == 5 and row["native_label"] == "Betula"
    )
    assert measured_zero["represented_nisp"] == 0
    assert measured_zero["reason"] == "reported_native_panel_count"
    assert measured_zero["native_metadata"]["element"] == "pollen"
    assert measured_zero["native_metadata"]["elementtype"] == "pollen"
    assert measured_zero["native_metadata"]["context"] is None
    fraction = next(
        row for row in actual.observations if row.numeric_status == "fractional"
    )
    assert fraction.amount == Fraction("7.00000000000000000000001")
    assert fraction.represented_nisp is None
    assert fraction.reason == "invalid_native_count"


@pytest.mark.parametrize(
    "drift",
    [
        "swap_equal_mass",
        "duplicate",
        "omit_zero",
        "replace_payload",
        "sample_float",
        "taxon_float",
        "dataset_float",
    ],
)
def test_source_binding_refuses_displaced_equal_mass_or_omitted_rows(
    drift: str,
) -> None:
    raw, _, audit = _source()
    supplied = deepcopy(audit)
    labels = {row["native_label"]: row for row in supplied["taxon_axis"]}
    birch = labels["Betula"]["cells"]
    hazel = labels["Corylus"]["cells"]
    if drift == "swap_equal_mass":
        for cells in (birch, hazel):
            cells[0]["sample_id"], cells[1]["sample_id"] = (
                cells[1]["sample_id"],
                cells[0]["sample_id"],
            )
    elif drift == "duplicate":
        birch.append(deepcopy(birch[0]))
    elif drift == "omit_zero":
        birch.pop(0)
    elif drift == "replace_payload":
        birch[0]["native_matches"][0]["context"] = "different measurement context"
    elif drift == "sample_float":
        birch[0]["sample_id"] = 5.0
    elif drift == "taxon_float":
        labels["Betula"]["taxon_id"] = 29.0
    else:
        supplied["dataset_id"] = 2.0
    with pytest.raises(
        ValueError,
        match="cells differ|occurs more than once|invalid sample owner|exact observation witness|integral dataset ownership",
    ):
        validate_window_counts(raw, supplied)


@pytest.mark.parametrize(
    ("before", "after", "refusal"),
    [
        (b'"analysisunitid": 46', b'"analysisunitid": 45', "analysis-unit owners"),
        (b'"analysisunitid": 46', b'"analysisunitid": true', "analysis-unit owners"),
        (b'"sampleid": 5', b'"sampleid": 5.0', "sample is invalid"),
        (b'"Corylus"', b'"Changed label"', "cells differ"),
        (b'"units": "NISP"', b'"units": "concentration"', "cells differ"),
    ],
)
def test_source_count_binding_refuses_captured_owner_or_metadata_drift(
    before: bytes,
    after: bytes,
    refusal: str,
) -> None:
    raw, _, audit = _source()
    with pytest.raises(ValueError, match=refusal):
        validate_window_counts(raw.replace(before, after, 1), audit)


def test_checked_native_window_dispositions_use_retained_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER")
    if selected is None:
        pytest.skip("Compiled count disposition checker was not selected")
    repository = Path(__file__).resolve().parents[6]
    sites = sample_contributions.read_contributions(
        repository, count_disposition_checker=Path(selected)
    )["sites"]
    assert sites["BOKE"]["full_pollen_N"] == 2553
    assert sites["KRAG"]["full_pollen_N"] == 3973
    assert (
        sites["BOKE"]["count_dispositions"]["represented_values_by_exact_unit"]["NISP"][
            "included"
        ]
        == "675"
    )
    assert (
        sites["KRAG"]["count_dispositions"]["represented_values_by_exact_unit"]["NISP"][
            "included"
        ]
        == "542"
    )

    original = subprocess.run

    def swapped(*args: Any, **kwargs: Any) -> Any:
        witness = json.loads(kwargs["input"])
        retained = [row for row in witness["observed"] if row["category"] == 5]
        first = retained[0]
        second = next(row for row in retained[1:] if row["amount"] != first["amount"])
        first["amount"], second["amount"] = second["amount"], first["amount"]
        kwargs["input"] = json.dumps(witness).encode()
        return original(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", swapped)
    with pytest.raises(ValueError, match="checker refused the represented roster"):
        sample_contributions.read_contributions(
            repository, sites=("BOKE",), count_disposition_checker=Path(selected)
        )


def test_invalid_pollen_denominator_can_publish_only_count_dispositions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER")
    if selected is None:
        pytest.skip("Compiled count disposition checker was not selected")
    repository = Path(__file__).resolve().parents[6]
    actual = sample_contributions.read_contributions(repository, sites=("BOKE",))
    owner = actual["sites"]["BOKE"]["samples"][0]["sample_id"]
    original = sample_contributions._pinned_bytes

    def invalid_unit(path: Path, size: int, digest: str) -> bytes:
        source = json.loads(original(path, size, digest))
        site = next(
            row["site"]
            for row in source["rows"]
            if row["site"]["dataset"]["datasetid"] == 54001
        )
        sample = next(
            row
            for row in site["collectionunit"]["dataset"]["samples"]
            if row["sampleid"] == owner
        )
        pollen = next(row for row in sample["datum"] if row["element"] == "pollen")
        pollen["units"] = "concentration"
        return json.dumps(source).encode()

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", invalid_unit)
    with pytest.raises(
        ValueError, match="Complete literal pollen denominator required"
    ):
        sample_contributions.read_contributions(repository, sites=("BOKE",))
    report = sample_contributions.read_contributions(
        repository, sites=("BOKE",), count_disposition_checker=Path(selected)
    )["sites"]["BOKE"]
    assert (
        report["source_contribution_status"] == "unavailable_invalid_pollen_denominator"
    )
    assert "full_pollen_N" not in report
    checked = report["count_dispositions"]
    assert checked["status"] == "verified_represented_native_counts"
    assert any(
        row["sample_id"] == owner
        and row["source_unit"] == "concentration"
        and row["disposition"] == "unresolved"
        and row["reason"] == "incompatible_native_metadata"
        and row["native_metadata"]["units"] == "concentration"
        and row["represented_nisp"] is None
        for row in checked["occurrence_dispositions"]
    )


@pytest.mark.parametrize(
    "mutation", ["omit_slot", "repeat_slot", "reclassify", "change_denominator"]
)
def test_unavailable_slots_and_denominator_reconcile_with_replayed_window(
    mutation: str,
) -> None:
    raw, _, audit = _source()
    ulmus = next(row for row in audit["taxon_axis"] if row["native_label"] == "Ulmus")
    omitted = next(cell for cell in ulmus["cells"] if cell["count"] is None)
    if mutation == "omit_slot":
        ulmus["cells"].remove(omitted)
    elif mutation == "repeat_slot":
        ulmus["cells"].append(dict(omitted))
    elif mutation == "reclassify":
        omitted["state"] = "incompatible_native_metadata"
    else:
        audit["known_window_native_pollen_N"] += 1
    with pytest.raises(ValueError, match="slot ledger differs from source replay"):
        validate_window_counts(raw, audit)
