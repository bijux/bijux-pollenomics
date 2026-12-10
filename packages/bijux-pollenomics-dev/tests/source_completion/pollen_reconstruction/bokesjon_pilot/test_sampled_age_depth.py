"""The selected BÖKE sampled curve keeps all owners and source limitations."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
    sampled_age_depth,
)


def _document() -> dict[str, Any]:
    return {
        "rows": [
            {
                "site": {
                    "siteid": 28872,
                    "dataset": {"datasetid": 54001},
                    "collectionunit": {
                        "collectionunitid": 39241,
                        "dataset": {
                            "datasetid": 54001,
                            "samples": [
                                {
                                    "sampleid": 1,
                                    "depth": Decimal("1.1"),
                                    "ages": [
                                        {
                                            "chronologyid": 38422,
                                            "agetype": "Calibrated radiocarbon years BP",
                                            "age": Decimal("-2.1"),
                                            "ageyounger": None,
                                            "ageolder": None,
                                        }
                                    ],
                                },
                                {
                                    "sampleid": 2,
                                    "depth": Decimal("2.1"),
                                    "ages": [
                                        {
                                            "chronologyid": 38422,
                                            "agetype": "Calibrated radiocarbon years BP",
                                            "age": Decimal("2.0"),
                                            "ageyounger": None,
                                            "ageolder": None,
                                        }
                                    ],
                                },
                            ],
                        },
                        "chronologies": [
                            {
                                "chronology": {
                                    "chronologyid": 38422,
                                    "chronology": {
                                        "modelagetype": "Calibrated radiocarbon years BP"
                                    },
                                }
                            }
                        ],
                    },
                }
            }
        ]
    }


def test_sampled_curve_detects_inversion_and_ambiguous_depth() -> None:
    document = _document()
    result = sampled_age_depth.summarize(document)
    assert result["source_sample_count"] == 2
    assert result["negative_age_owner_ids"] == [1]
    assert result["adjacent_comparisons"] == 1
    assert result["inversions"] == []
    assert result["order_status"] == "nondecreasing"
    inverse = deepcopy(document)
    inverse["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][1]["ages"][0][
        "age"
    ] = Decimal("-3")
    changed = sampled_age_depth.summarize(inverse)
    assert changed["order_status"] == "inversion_observed"
    assert changed["inversions"] == [{"shallower_sample_id": 1, "deeper_sample_id": 2}]
    tied = deepcopy(document)
    tied["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][1]["depth"] = (
        Decimal("1.1")
    )
    changed = sampled_age_depth.summarize(tied)
    assert changed["order_status"] == "ambiguous_depth"
    assert changed["adjacent_comparisons"] is None
    assert changed["inversions"] is None and changed["equal_age_pairs"] is None
    assert len(changed["owners"]) == 2


def test_sampled_curve_keeps_negative_age_when_depth_unknown() -> None:
    document = _document()
    document["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]["depth"] = (
        None
    )
    result = sampled_age_depth.summarize(document)
    assert len(result["owners"]) == 2
    assert result["negative_age_owner_ids"] == [1]
    assert result["order_status"] == "unknown_support"
    assert result["adjacent_comparisons"] is None
    assert result["inversions"] is None and result["equal_age_pairs"] is None


def test_sampled_curve_allows_equal_ages_without_claiming_strict_order() -> None:
    document = _document()
    sample = document["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][1]
    sample["ages"][0]["age"] = Decimal("-2.1")
    result = sampled_age_depth.summarize(document)
    assert result["order_status"] == "nondecreasing"
    assert result["equal_age_pairs"] == 1 and result["inversions"] == []


def test_sampled_curve_keeps_ambiguous_selected_age_as_unknown() -> None:
    document = _document()
    sample = document["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]
    sample["ages"].append(deepcopy(sample["ages"][0]))
    result = sampled_age_depth.summarize(document)
    assert len(result["owners"]) == 2
    assert result["owners"][0]["selected_age_claim_count"] == 2
    assert result["order_status"] == "unknown_support"
    assert result["adjacent_comparisons"] is None


def test_real_public_boke_sampled_curve_and_default_reader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[6]
    original = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return original(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    base = sample_contributions.read_contributions(root, sites=("BOKE",))
    result = sample_contributions.read_contributions(
        root, sites=("BOKE",), include_sampled_age_depth=True
    )
    assert "sampled_age_depth" not in base["sites"]["BOKE"]
    curve = result["sites"]["BOKE"]["sampled_age_depth"]
    assert curve["source_sample_count"] == len(curve["owners"]) == 52
    assert curve["adjacent_comparisons"] == 51
    assert curve["order_status"] == "nondecreasing" and curve["inversions"] == []
    assert curve["equal_age_pairs"] == 0
    assert len(curve["negative_age_owner_ids"]) == 2
    assert curve["chronology_id"] == 38422
    assert "not an uncertainty" in curve["scope"]
