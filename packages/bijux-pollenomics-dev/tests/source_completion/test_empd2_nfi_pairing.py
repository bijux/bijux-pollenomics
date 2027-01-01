"""Outcome-free EMPD2–NFI public refusal contract."""

from __future__ import annotations

import csv
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Any

from pyproj import Transformer
import pytest

from bijux_pollenomics_dev.source_completion.empd2_nfi_pairing import (
    COMMON_GAPS,
    NFI_LOCATION_FIELDS,
    SOURCE_FIELDS,
    SOURCE_INPUTS,
    build,
    decision_rows,
    public_rows,
    review_inputs,
)

REPOSITORY = Path(__file__).resolve().parents[4]


def test_tracked_guide_and_refusal_fields() -> None:
    guide, expected = SOURCE_INPUTS["slu-calibration-guide.pdf"]
    assert sha256((REPOSITORY / guide).read_bytes()).hexdigest() == expected
    assert "nfi_tree_measurement_values_and_units" in COMMON_GAPS
    assert "reviewed_nonnull_benchmark_minimum_and_thresholds" in COMMON_GAPS


def test_local_review_inputs_remain_source_bound_when_present() -> None:
    private_root = os.environ.get("BIJUX_POLLENOMICS_SOURCE_ROOT")
    if private_root is None or any(
        not (
            (REPOSITORY if name == "slu-calibration-guide.pdf" else Path(private_root))
            / path
        ).is_file()
        for name, (path, _) in SOURCE_INPUTS.items()
    ):
        pytest.skip("private review reports are optional local source inputs")
    projection, dossier, spatial = review_inputs(REPOSITORY, Path(private_root))
    assert projection["candidate_count"] == 16
    assert projection["admitted_pair_count"] == 0
    assert dossier["selected_lead_count"] == 16
    assert (
        spatial["thresholds_descriptive_only"]["1000"][
            "candidate_plot_year_sample_pairs"
        ]
        == 53
    )
    assert spatial["worksheet_access"].endswith(
        "no tree measurements displayed or scored"
    )


def test_missing_rows_and_positive_admission_refused() -> None:
    projection = {"candidate_count": 16, "admitted_pair_count": 0}
    dossier = {"selected_lead_count": 16}
    with pytest.raises(ValueError, match="denominator changed"):
        decision_rows(projection, dossier, [])
    projection["admitted_pair_count"] = 1
    with pytest.raises(ValueError, match="denominator changed"):
        decision_rows(projection, dossier, [])


def test_existing_destination_refused_before_private_source_access(
    tmp_path: Path,
) -> None:
    output = tmp_path / "existing"
    output.mkdir()
    with pytest.raises(ValueError, match="Absent output destination required"):
        build(REPOSITORY, tmp_path, output)


def test_public_projection_excludes_source_plot_location_and_key() -> None:
    source_row: dict[str, object] = {
        "candidate_id": "empd2-nfi:sample:nfi-tract-plot-year",
        "empd2_sample": "sample",
        "nfi_source_sha256": "a" * 64,
        "nfi_tract": "tract",
        "nfi_plot": "plot",
        "nfi_year": "year",
        "nfi_inventory_date_source_native": "date",
        "nfi_easting_sweref99tm": 500000.0,
        "nfi_northing_sweref99tm": 7000000.0,
        "nfi_longitude_wgs84": 15.0,
        "nfi_latitude_wgs84": 63.0,
    }
    source_row.update(
        {field: "refused" for field in SOURCE_FIELDS if field not in source_row}
    )
    public = public_rows([source_row])[0]
    assert NFI_LOCATION_FIELDS.isdisjoint(public)
    assert "tract" not in str(public)
    assert "plot-year" not in str(public)
    assert len(str(public["nfi_row_identity_sha256"])) == 64


def test_governed_zero_pair_ledger_matches_captured_producer() -> None:
    root = REPOSITORY / "docs/report/validation/empd2-nfi-pairing"
    report = json.loads((root / "report.json").read_text())
    ledger = (root / "pairs.csv").read_bytes()
    with (root / "pairs.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    capture = json.loads(
        (
            REPOSITORY / "data/validation/empd2-nfi-pairing-source-capture/capture.json"
        ).read_bytes()
    )
    producer = next(
        value
        for key, value in capture["members"].items()
        if key.endswith("/empd2_nfi_pairing.py")
    )
    assert report["input_sha256"]["producer"] == producer["sha256"]
    assert report["pairs_csv"] == {
        "bytes": len(ledger),
        "sha256": sha256(ledger).hexdigest(),
    }
    for path, digest in SOURCE_INPUTS.values():
        assert report["input_sha256"][path.as_posix()] == digest
    assert len(rows) == report["denominators"]["current_benchmark_refusals"] == 16
    assert report["denominators"]["measured_pairs_admitted"] == 0
    assert all(row["scientific_admission"] == "false" for row in rows)
    assert all(
        row["current_benchmark_decision"] == "refused_missing_pair_evidence"
        for row in rows
    )
    assert all(NFI_LOCATION_FIELDS.isdisjoint(row) for row in rows)


def _pairing_fixture() -> tuple[
    dict[str, Any], dict[str, Any], list[tuple[str, str, str, str, float, float]]
]:
    from bijux_pollenomics_dev.source_completion.empd2_nfi_reference.projection import (
        digest,
    )

    rows = [
        ("2020", str(index), "plot", "2020-08-01", 500000.0, 6500000.0)
        for index in range(43_892)
    ]
    lon, lat = Transformer.from_crs("EPSG:3006", "EPSG:4326", always_xy=True).transform(
        500000, 6500000
    )
    dossiers = []
    candidates = []
    for index in range(16):
        sample = f"sample-{index:02}"
        shared = {
            "pollen_sample": sample,
            "nfi_tract": str(index),
            "nfi_plot": "plot",
            "nfi_year": "2020",
            "nfi_inventory_date_source_native": "2020-08-01",
            "distance_m_wgs84": 0.0,
        }
        dossier = {
            "spatial_lead": shared.copy(),
            "collection_time_status": "not_authenticated_from_source_fields",
            "source_metadata_excluding_vegdescription": {
                "samplename": sample,
                "longitude": lon,
                "latitude": lat,
                "agebp": 0,
                "ageuncertainty": "A",
            },
        }
        dossiers.append(dossier)
        candidates.append(
            {
                **shared,
                "record_id": f"empd2-nfi:{sample}:nfi-{index}-plot-2020",
                "source_row_sha256": digest(dossier),
                "pollen_longitude": lon,
                "pollen_latitude": lat,
                "cross_source_identity_status": "not_established",
            }
        )
    return (
        {"candidate_count": 16, "admitted_pair_count": 0, "candidate_rows": candidates},
        {"selected_lead_count": 16, "rows": dossiers},
        rows,
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "replacement",
        "extra",
        "missing",
        "id",
        "native",
        "point",
        "stored",
        "transformed",
        "residual",
    ],
)
def test_pairing_refuses_custody_and_distance_defects(mutation: str) -> None:
    projection, dossier, rows = _pairing_fixture()
    target = projection["candidate_rows"][1]
    if mutation == "replacement":
        target["pollen_sample"] = projection["candidate_rows"][0]["pollen_sample"]
    elif mutation == "extra":
        dossier["rows"].append(dossier["rows"][0].copy())
    elif mutation == "missing":
        projection["candidate_rows"].pop()
    elif mutation == "id":
        target["record_id"] = projection["candidate_rows"][0]["record_id"]
    elif mutation == "native":
        rows[1] = (*rows[1][:4], float("inf"), 6500000)
    elif mutation == "point":
        target["pollen_latitude"] = float("nan")
    elif mutation == "stored":
        target["distance_m_wgs84"] = float("nan")
    elif mutation == "transformed":
        rows[1] = (*rows[1][:4], 1e100, 6500000)
    else:
        from bijux_pollenomics_dev.source_completion.empd2_nfi_reference.projection import (
            digest,
        )

        target["distance_m_wgs84"] = 0.1
        dossier["rows"][1]["spatial_lead"]["distance_m_wgs84"] = 0.1
        target["source_row_sha256"] = digest(dossier["rows"][1])
    with pytest.raises(
        ValueError,
        match="identities differ|dossier row|geometry or distance|transformed coordinate|geodesic source",
    ):
        decision_rows(projection, dossier, rows)


def test_pairing_preserves_all_sixteen_refusals_under_input_reversal() -> None:
    projection, dossier, rows = _pairing_fixture()
    expected = decision_rows(projection, dossier, rows)
    projection["candidate_rows"].reverse()
    dossier["rows"].reverse()
    rows.reverse()
    assert decision_rows(projection, dossier, rows) == expected
    assert len(expected) == 16 and all(
        row["scientific_admission"] == "false" for row in expected
    )


@pytest.mark.parametrize(
    "mutation",
    ["historical", "producer", "successor", "capture", "scope_type", "nested_type"],
)
def test_pairing_verifier_keeps_historical_and_current_epochs_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    """A replay cannot replace the historical capsule or hide current drift."""
    import runpy

    verifier = runpy.run_path(str(REPOSITORY / "reports/verify.py"))[
        "verify_empd2_nfi_pairing"
    ]
    files = (
        "docs/report/validation/empd2-nfi-pairing/report.json",
        "docs/report/validation/empd2-nfi-pairing/pairs.csv",
        "docs/report/validation/empd2-nfi-pairing/nfi-measurement-schema.json",
        "data/validation/empd2-nfi-pairing-source-capture/capture.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/empd2_nfi_pairing.py",
        "reports/science/vegetation-reference/empd2-nfi-current-direct-replay.json",
    )
    for name in files:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPOSITORY / name).read_bytes())
    monkeypatch.setitem(verifier.__globals__, "ROOT", tmp_path)
    monkeypatch.setitem(
        verifier.__globals__,
        "EMPD2_NFI",
        tmp_path / "docs/report/validation/empd2-nfi-pairing",
    )
    verifier()
    changed = {
        "historical": files[0],
        "producer": files[4],
        "successor": files[5],
        "capture": files[3],
        "scope_type": files[5],
        "nested_type": files[5],
    }[mutation]
    path = tmp_path / changed
    if mutation == "producer":
        path.write_bytes(path.read_bytes() + b"\n")
    else:
        data = json.loads(path.read_bytes())
        if mutation == "historical":
            data["denominators"]["current_benchmark_refusals"] = 15
        elif mutation == "successor":
            data["current_report"]["denominators"]["measured_pairs_admitted"] = 1
        elif mutation == "scope_type":
            data["scope"]["source_rights_reviewed"] = 0
        elif mutation == "nested_type":
            data["current_report"]["decision"]["evaluation_performed"] = 0
        else:
            data["member_count"] -= 1
        path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        verifier()
