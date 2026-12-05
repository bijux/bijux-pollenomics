"""Chronology depth diagnostics must respect retained sample variants."""

from copy import deepcopy
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology.quality import (
    assess_neotoma_chronology_quality,
)
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from tests.support.neotoma import download_row

from .quality_source import source


def test_native_duplicate_sample_depth_conflict_does_not_select_a_variant() -> None:
    row = cast(dict[str, Any], download_row())
    samples = row["site"]["collectionunit"]["dataset"]["samples"]
    other = deepcopy(samples[0])
    other.update(depth=100, ages=[], datum=[])
    samples.append(other)
    snapshot = cast(
        dict[str, Any],
        build_neotoma_relational_snapshot(
            [row], source_snapshot_id="source", build_id="build"
        ),
    )
    assert any(
        c["conflict_kind"] == "sample_payload_conflict" for c in snapshot["conflicts"]
    )
    result = assess_neotoma_chronology_quality(
        **{
            key: snapshot[key]
            for key in (
                "samples",
                "age_claims",
                "chronologies",
                "chronology_controls",
                "conflicts",
            )
        }
    )
    profile = next(
        p for p in result["profiles"] if p["chronology_id"].endswith(":7001")
    )
    assert (
        profile["point_age_order_status"]
        == "unavailable_conflicting_source_sample_depth"
    )
    assert profile["sample_ids_outside_control_midpoint_envelope"] == []
    assert profile["captured_bottom_sample_ids"] == []
    assert (
        "conflicting_source_sample_depth"
        in result["sample_flags"]["neotoma:sample:9202"]
    )
    assert result["source_profile"]["eligibility_changed"] is False


@pytest.mark.parametrize(
    "kind",
    [
        "metadata",
        "empty_payload",
        "depth",
        "missing",
        "owner",
        "malformed",
        "invalid_payload",
        "missing_payload",
    ],
)
def test_sample_conflict_only_invalidates_relevant_depth_support(kind: str) -> None:
    data = source()
    baseline = assess_neotoma_chronology_quality(**data)
    sample = data["samples"][0]
    other = deepcopy(sample)
    if kind == "metadata":
        other["source_payload"]["note"] = "alternate"
    elif kind == "empty_payload":
        other["source_payload"] = {}
    elif kind == "depth":
        other["source_depth"] = 20
    elif kind == "missing":
        other["source_depth"] = None
    elif kind == "owner":
        other["dataset_id"] = "dataset:other"
    elif kind == "invalid_payload":
        other["source_payload"] = "invalid"
    elif kind == "missing_payload":
        other.pop("source_payload")
    variants = [sample, other] if kind != "malformed" else [sample, None]
    data["conflicts"] = [
        {
            "conflict_kind": "sample_payload_conflict",
            "subject_id": sample["sample_id"],
            "detail": {"variants": variants},
        }
    ]
    result = assess_neotoma_chronology_quality(**data)
    if kind in {"metadata", "empty_payload"}:
        assert result["profiles"] == baseline["profiles"]
        assert result["sample_flags"] == baseline["sample_flags"]
    else:
        profile = result["profiles"][0]
        assert (
            profile["point_age_order_status"]
            == "unavailable_conflicting_source_sample_depth"
        )
        assert profile["depth_profile_complete"] is False
        assert profile["captured_top_sample_ids"] == []
        assert profile["captured_bottom_sample_ids"] == []
        assert profile["maximum_adjacent_depth_gap_cm"] is None
        assert (
            "conflicting_source_sample_depth"
            in result["sample_flags"][sample["sample_id"]]
        )


def test_conflicting_sample_unit_is_not_hidden_by_canonical_variant() -> None:
    data = source()
    sample = data["samples"][0]
    other = deepcopy(sample)
    other["source_payload"]["depthunits"] = "mm"
    data["conflicts"] = [
        {
            "conflict_kind": "sample_payload_conflict",
            "subject_id": sample["sample_id"],
            "detail": {"variants": [sample, other]},
        }
    ]
    result = assess_neotoma_chronology_quality(**data)
    profile = result["profiles"][0]
    assert (
        profile["depth_coordinate_status"]
        == "refused_explicit_depth_unit_contradiction"
    )
    assert profile["point_age_order_status"] == "unavailable_depth_unit_contradiction"
    assert profile["captured_top_sample_ids"] == []
