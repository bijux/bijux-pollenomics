"""Trace native Neotoma depth values into Nordic sequence support."""

from __future__ import annotations

import json
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from bijux_pollenomics_dev.source_completion.nordic.sequence_support import (
    _bind_native_age_claim,
    scope_support,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
)


def _source(
    depths: tuple[object, object], ages: tuple[object, object]
) -> dict[str, Any]:
    samples = [
        {
            "sampleid": sample_id,
            "analysisunitid": sample_id + 100,
            "depth": depth,
            "ages": [{"age": age, "agetype": "Calendar years BP", "chronologyid": 7}],
            "datum": [],
        }
        for sample_id, depth, age in zip((1, 2), depths, ages, strict=True)
    ]
    return {
        "data": [
            {
                "site": {
                    "siteid": 20,
                    "collectionunit": {
                        "collectionunitid": 30,
                        "defaultchronology": 7,
                        "chronologies": [
                            {
                                "chronology": {
                                    "chronologyid": 7,
                                    "chronology": {"modelagetype": "Calendar years BP"},
                                    "chroncontrols": [],
                                }
                            }
                        ],
                        "dataset": {"datasetid": 40, "samples": samples},
                    },
                }
            }
        ]
    }


def _support(source: bytes) -> dict[str, Any]:
    decoded = decode_neotoma_json_object(source)
    snapshot = build_neotoma_relational_snapshot(
        decoded["data"],
        source_snapshot_id="controlled-source",
        build_id="controlled-build",
    )
    age_claims = snapshot["age_claims"]
    samples = snapshot["samples"]
    assert isinstance(age_claims, list) and isinstance(samples, list)
    claims = {row["subject_id"]: row for row in age_claims}
    raw = decode_neotoma_source(source)["data"][0]["site"]["collectionunit"]["dataset"][
        "samples"
    ]
    source_ages = {f"neotoma:sample:{row['sampleid']}": row["ages"] for row in raw}
    assert len(claims) == len(samples) == 2
    assert all(
        claim["source_age_type"] == "Calendar years BP"
        and claim["source_age_unit"] == "year"
        and claim["subject_type"] == "sample"
        for claim in claims.values()
    )
    records = [
        {
            "sample_id": row["sample_id"],
            "source_depth": row["source_depth"],
            "source_age_bp": _bind_native_age_claim(
                claims[row["sample_id"]], source_ages[row["sample_id"]]
            ),
            "age_type": claims[row["sample_id"]]["source_age_type"],
            "chronology_id": claims[row["sample_id"]]["chronology_id"],
            "age_status": "resolved_source_age",
        }
        for row in samples
    ]
    return scope_support(records, {})


def test_retained_strings_ties_and_age_reversal_cross_source_boundary() -> None:
    distinct = _support(
        json.dumps(
            _source(("1.00000000000000001", "1.00000000000000002"), (100, 200))
        ).encode()
    )
    assert distinct["depth_boundary_status"] == "resolved_native_depth_order"
    assert distinct["maximum_adjacent_depth_gap_native"] == "1E-17"
    assert distinct["age_order_status"] == "resolved_source_point_age_order"
    tied = _support(json.dumps(_source((1, 1), (100, 200))).encode())
    assert "duplicate_depth" in tied["reason_codes"]
    reversal = _support(json.dumps(_source((1, 2), (200, 100))).encode())
    assert "age_reversal_with_depth" in reversal["reason_codes"]


def test_lossy_numeric_source_depth_is_refused_before_relational_projection() -> None:
    body = (
        json.dumps(_source(("DEPTH", 2), (100, 200)))
        .replace('"DEPTH"', "1.00000000000000001")
        .encode()
    )
    with pytest.raises(ValueError, match="depth.*precision"):
        _support(body)


def test_lossy_numeric_point_ages_cannot_hide_a_source_reversal() -> None:
    body = (
        json.dumps(_source((1, 2), (1, 2)))
        .replace('"age": 1', '"age": 100.000000000000002')
        .replace('"age": 2', '"age": 100.000000000000001')
        .encode()
    )
    with pytest.raises(ValueError, match="native age claim does not uniquely match"):
        _support(body)
    exact_strings = _support(
        json.dumps(
            _source((1, 2), ("100.000000000000002", "100.000000000000001"))
        ).encode()
    )
    assert "age_reversal_with_depth" in exact_strings["reason_codes"]
