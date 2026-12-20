"""Check a retained native chronology through its actual map-quality reader."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology.quality import (
    assess_neotoma_chronology_quality,
)
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from bijux_pollenomics.reporting.map_document.evidence_projection.neotoma_metadata.chronology import (
    chronology_quality_tables,
)

SURFACES = ("samples", "age_claims", "chronologies", "chronology_controls", "conflicts")
SITE = "neotoma:site:28872"
SAMPLE = "neotoma:sample:552391"


@pytest.fixture(scope="module")
def retained_boke() -> dict[str, Any]:
    checkout = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "pyproject.toml").is_file() and (parent / "packages").is_dir()
    )
    root = Path(os.environ.get("BIJUX_BOKE_SOURCE_ROOT", checkout))
    path = root / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
    if not path.is_file():
        pytest.skip("retained Neotoma part-008 is not available in this checkout")
    raw = path.read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134"
    )
    document = json.loads(raw)
    rows = [
        row for row in document["rows"] if row["site"]["dataset"]["datasetid"] == 54001
    ]
    assert len(rows) == 1
    return build_neotoma_relational_snapshot(
        rows, source_snapshot_id="retained-boke", build_id="readback"
    )


def _readback(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    source = assess_neotoma_chronology_quality(**{key: data[key] for key in SURFACES})
    projection = chronology_quality_tables(
        {key: (data[key], ()) for key in SURFACES}, {SITE}
    )[SITE]
    return source, projection


def _table_rows(table: dict[str, Any]) -> list[dict[str, Any]]:
    return [dict(zip(table["fields"], row, strict=True)) for row in table["records"]]


def test_native_boke_point_and_missing_bounds_reach_map_reader(
    retained_boke: dict[str, Any],
) -> None:
    claim = next(
        row for row in retained_boke["age_claims"] if row["subject_id"] == SAMPLE
    )
    assert (claim["source_age_value"], claim["source_age_unit"]) == (10, "year")
    assert claim["source_age_younger"] is None and claim["source_age_older"] is None
    source, projection = _readback(retained_boke)
    assert projection["site_denominators"] == {
        "samples": 52,
        "age_claims": 52,
        "profiles": 1,
    }
    profile = source["profiles"][0]
    assert profile["chronology_id"] == "neotoma:chronology:39241:38422"
    assert profile["source_age_type"] == "Calibrated radiocarbon years BP"
    assert profile["depth_coordinate_status"] == "documented_source_cm_midpoints"
    assert profile["source_point_count"] == 52
    assert profile["point_age_order_status"] == "ordered_source_points"
    signed = [
        row
        for row in retained_boke["age_claims"]
        if row["admission_reason"] == "negative_bp"
    ]
    assert sorted(row["source_age_value"] for row in signed) == [-39.6, -22.1]
    assert all(row["comparability_status"] == "refused" for row in signed)
    assert all(
        source["claim_diagnostics"][row["chronology_claim_id"]]["point_status"]
        == "finite_signed_source_point_analytically_refused"
        for row in signed
    )
    assert _table_rows(projection["profiles"])[0] == profile
    diagnostic = source["claim_diagnostics"][claim["chronology_claim_id"]]
    assert diagnostic["point_status"] == "finite_source_point_age"
    assert (
        next(
            row
            for row in _table_rows(projection["claim_diagnostics"])
            if row["chronology_claim_id"] == claim["chronology_claim_id"]
        )["point_status"]
        == diagnostic["point_status"]
    )


def test_native_wrong_unit_and_conflicting_depth_remain_unavailable(
    retained_boke: dict[str, Any],
) -> None:
    claim = next(
        row for row in retained_boke["age_claims"] if row["subject_id"] == SAMPLE
    )
    wrong_unit = copy.deepcopy(retained_boke)
    next(
        row
        for row in wrong_unit["age_claims"]
        if row["chronology_claim_id"] == claim["chronology_claim_id"]
    )["source_age_unit"] = "ka"
    source, projection = _readback(wrong_unit)
    assert (
        source["claim_diagnostics"][claim["chronology_claim_id"]]["point_status"]
        == "unavailable_calendar_age_basis"
    )
    assert (
        next(
            row
            for row in _table_rows(projection["claim_diagnostics"])
            if row["chronology_claim_id"] == claim["chronology_claim_id"]
        )["point_status"]
        == "unavailable_calendar_age_basis"
    )
    sample = next(row for row in retained_boke["samples"] if row["sample_id"] == SAMPLE)
    alternate = copy.deepcopy(sample)
    alternate["source_depth"] += 1
    for variants in ([sample, alternate], [alternate, sample]):
        changed = copy.deepcopy(retained_boke)
        changed["conflicts"] = [
            {
                "conflict_kind": "sample_payload_conflict",
                "subject_id": SAMPLE,
                "detail": {"variants": variants},
            }
        ]
        source, projection = _readback(changed)
        assert (
            source["profiles"][0]["point_age_order_status"]
            == "unavailable_conflicting_source_sample_depth"
        )
        assert (
            _table_rows(projection["profiles"])[0]["point_age_order_status"]
            == "unavailable_conflicting_source_sample_depth"
        )
        assert "conflicting_source_sample_depth" in source["sample_flags"][SAMPLE]


def test_native_substituted_control_is_not_a_valid_depth_envelope(
    retained_boke: dict[str, Any],
) -> None:
    data = copy.deepcopy(retained_boke)
    control = data["chronology_controls"][0]
    alternate = copy.deepcopy(control)
    alternate["chronology_id"] = "neotoma:chronology:wrong"
    data["conflicts"] = [
        {
            "conflict_kind": "chronology_control_payload_conflict",
            "subject_id": control["chronology_control_id"],
            "detail": {"variants": [control, alternate]},
        }
    ]
    source, projection = _readback(data)
    expected = "unavailable_conflicting_control_depth_support"
    assert source["profiles"][0]["control_envelope_status"] == expected
    assert _table_rows(projection["profiles"])[0]["control_envelope_status"] == expected
    assert source["profiles"][0]["sample_ids_outside_control_midpoint_envelope"] == []
