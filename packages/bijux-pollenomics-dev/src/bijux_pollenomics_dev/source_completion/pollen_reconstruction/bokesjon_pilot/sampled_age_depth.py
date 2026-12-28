"""Account for the sampled BÖKE age/depth point curve."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any


def _numeric(value: object) -> bool:
    return type(value) is int or (type(value) is Decimal and value.is_finite())


def summarize(document: dict[str, Any]) -> dict[str, Any]:
    """Keep every owner and compare selected point ages by native depth."""
    if any(
        row["site"]["dataset"]["datasetid"] == 54001
        and type(row["site"]["dataset"]["datasetid"]) is not int
        for row in document["rows"]
    ):
        raise ValueError("Bokesjon source dataset identity differs")
    sites = [
        row["site"]
        for row in document["rows"]
        if type(row["site"]["dataset"]["datasetid"]) is int
        and row["site"]["dataset"]["datasetid"] == 54001
    ]
    if (
        len(sites) != 1
        or type(sites[0]["siteid"]) is not int
        or sites[0]["siteid"] != 28872
    ):
        raise ValueError("Sampled curve source site or dataset differs")
    core = sites[0]["collectionunit"]
    if (
        type(core["collectionunitid"]) is not int
        or core["collectionunitid"] != 39241
        or type(core["dataset"]["datasetid"]) is not int
        or core["dataset"]["datasetid"] != 54001
    ):
        raise ValueError("Sampled curve core identity differs")
    if any(
        row["chronology"]["chronologyid"] == 38422
        and type(row["chronology"]["chronologyid"]) is not int
        for row in core["chronologies"]
    ):
        raise ValueError("Sampled curve chronology identity differs")
    models = [
        row["chronology"]
        for row in core["chronologies"]
        if type(row["chronology"]["chronologyid"]) is int
        and row["chronology"]["chronologyid"] == 38422
    ]
    if (
        len(models) != 1
        or models[0]["chronology"]["modelagetype"] != "Calibrated radiocarbon years BP"
    ):
        raise ValueError("Sampled curve chronology identity or age type differs")
    samples = core["dataset"]["samples"]
    ids = [row["sampleid"] for row in samples]
    if (
        not ids
        or any(type(owner) is not int or owner <= 0 for owner in ids)
        or len(ids) != len(set(ids))
    ):
        raise ValueError("Sampled curve owner identity differs")
    owners = []
    depth_by_owner: dict[int, Decimal] = {}
    for sample in samples:
        depth = sample.get("depth")
        if any(
            row.get("chronologyid") == 38422
            and type(row.get("chronologyid")) is not int
            for row in sample["ages"]
        ):
            raise ValueError("Sampled curve chronology identity differs")
        claims = [row for row in sample["ages"] if row.get("chronologyid") == 38422]
        selected = claims[0] if len(claims) == 1 else {}
        age = selected.get("age")
        valid_age = (
            len(claims) == 1
            and selected.get("agetype") == "Calibrated radiocarbon years BP"
            and _numeric(age)
        )
        valid_depth = _numeric(depth)
        if valid_depth:
            depth_by_owner[sample["sampleid"]] = Decimal(depth)
        owners.append(
            {
                "sample_id": sample["sampleid"],
                "native_depth": str(depth) if depth is not None else None,
                "point_age_bp": str(age) if age is not None else None,
                "age_younger_bp": str(selected["ageyounger"])
                if selected.get("ageyounger") is not None
                else None,
                "age_older_bp": str(selected["ageolder"])
                if selected.get("ageolder") is not None
                else None,
                "selected_age_claim_count": len(claims),
                "selected_age_status": "valid" if valid_age else "unknown",
                "status": "comparable" if valid_age and valid_depth else "unknown",
            }
        )
    complete = all(row["status"] == "comparable" for row in owners)
    duplicate_depths = sorted(
        str(depth)
        for depth, count in Counter(depth_by_owner.values()).items()
        if count > 1
    )
    ordered = sorted(
        owners,
        key=lambda row: (
            depth_by_owner.get(row["sample_id"], Decimal("Infinity")),
            row["sample_id"],
        ),
    )
    inversions: list[dict[str, int]] | None = None
    equal_age_pairs: int | None = None
    comparisons = None
    if complete and not duplicate_depths:
        comparisons = len(ordered) - 1
        inversions = []
        equal_age_pairs = 0
        for shallow, deep in zip(ordered, ordered[1:], strict=False):
            a, b = Decimal(shallow["point_age_bp"]), Decimal(deep["point_age_bp"])
            if b < a:
                inversions.append(
                    {
                        "shallower_sample_id": shallow["sample_id"],
                        "deeper_sample_id": deep["sample_id"],
                    }
                )
            elif a == b:
                equal_age_pairs += 1
    status = (
        "ambiguous_depth"
        if duplicate_depths
        else "unknown_support"
        if not complete
        else "inversion_observed"
        if inversions
        else "nondecreasing"
    )
    negative = [
        row["sample_id"]
        for row in ordered
        if row["selected_age_status"] == "valid" and Decimal(row["point_age_bp"]) < 0
    ]
    return {
        "dataset_id": 54001,
        "collection_unit_id": 39241,
        "chronology_id": 38422,
        "source_sample_count": len(owners),
        "owners": ordered,
        "duplicate_native_depths": duplicate_depths,
        "adjacent_comparisons": comparisons,
        "inversions": inversions,
        "equal_age_pairs": equal_age_pairs,
        "order_status": status,
        "negative_age_owner_ids": negative,
        "continuous_monotonicity": "unverified",
        "depth_orientation": "increasing source-native depth treated as deeper for this comparison",
        "depth_unit": "source-native depth; unit not independently qualified here",
        "scope": "Reported selected point ages only; not an uncertainty law, age-depth fit, calibration, historical input proof or scientific admission.",
    }
