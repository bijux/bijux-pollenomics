"""Historical lookup endpoints are native source witnesses, never approved taxa."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast
from unittest.mock import Mock

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    build_age_claim,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review.decisions import (
    build_review,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review.source import (
    SourceReview,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.decisions import (
    source_decisions,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.chronology_claims import (
    prequalify_historical_profiles,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.endpoints import (
    review_endpoints,
    source_window,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.historical_policy import (
    classify_occurrences,
    read_policy,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.claims import (
    classify_claim,
)

from .test_profiles import counts


def frame() -> dict[str, Any]:
    result = counts()
    for sample in result["samples"]:
        sample["retained_screen_status"] = "necessary_candidate"
    for row in result["observations"]:
        row.update(
            numeric_status="nonnegative_integer",
            exact_integer=row["exact_numeric_value"],
            historical_lookup="Secale",
            historical_count=int(row["exact_numeric_value"]),
            native_source_locator='{"datum":0}',
        )
    return result


def claim(sample: dict[str, Any], point: int, *, model: int = 9) -> dict[str, Any]:
    unit = sample["collection_unit_id"].rsplit(":", 1)[1]
    native = {
        "age": point,
        "agetype": "Calibrated radiocarbon years BP",
        "chronologyid": model,
        "ageyounger": None,
        "ageolder": None,
    }
    return build_age_claim(
        native,
        occurrence=1,
        sample_id=sample["sample_id"],
        dataset_id=sample["dataset_id"],
        collection_unit_id=sample["collection_unit_id"],
        site_id=sample["site_id"],
        country_code=sample["country_code"],
        default_source_id=None,
        chronology_ids_by_source={str(model): f"neotoma:chronology:{unit}:{model}"},
        source_snapshot_id="source",
        build_id="build",
        orphans=[],
    )


def test_exact_sample_age_join_rejects_ancient_dataset_level_support() -> None:
    raw = frame()
    ages = {
        sample["sample_id"]: [claim(sample, point)]
        for sample, point in zip(raw["samples"][:3], (4000, 170, 30), strict=True)
    }
    raw["observations"] = raw["observations"][:1]
    product = review_endpoints(raw, raw["observations"], ages, {})
    assert product["pairs"][0]["pattern"] == "neither"
    assert product["pairs"][0]["younger"]["observable_samples"] == 0
    assert product["pairs"][0]["younger"]["positive_sample_ids"] == []
    actual = [
        row for row in product["window_witnesses"] if row["observation_id"] is not None
    ]
    missing = [
        row for row in product["window_witnesses"] if row["observation_id"] is None
    ]
    assert len(actual) == 1 and actual[0]["window"] != 0
    assert actual[0]["chronology_claim_id"]
    assert len(missing) == 2 and all(row["historical_count"] is None for row in missing)
    assert product["pairs"][0]["younger"]["reported_direct_nisp"] is None
    assert product["pairs"][0]["younger"]["direct_row_sum_nisp"] == 0
    assert (
        product["pairs"][0]["younger"]["detection_state"]
        == "no_reported_direct_channel_unknown_not_zero"
    )


@pytest.mark.parametrize("point_present", [True, False])
def test_bound_only_interval_remains_comparable_without_a_point_window(
    point_present: bool,
) -> None:
    raw = frame()
    sample = raw["samples"][0]
    unit = sample["collection_unit_id"].rsplit(":", 1)[1]
    native: dict[str, Any] = {
        "agetype": "Calibrated radiocarbon years BP",
        "chronologyid": 9,
        "ageyounger": 100,
        "ageolder": 200,
    }
    if point_present:
        native["age"] = None
    native_before = deepcopy(native)
    assert source_window(native) is None
    assert native == native_before
    bound = build_age_claim(
        native,
        occurrence=1,
        sample_id=sample["sample_id"],
        dataset_id=sample["dataset_id"],
        collection_unit_id=sample["collection_unit_id"],
        site_id=sample["site_id"],
        country_code=sample["country_code"],
        default_source_id=None,
        chronology_ids_by_source={"9": f"neotoma:chronology:{unit}:9"},
        source_snapshot_id="source",
        build_id="build",
        orphans=[],
    )
    assert bound["comparability_status"] == "comparable"
    assert classify_claim(bound) == "unresolved_source_interval"
    other = raw["samples"][2]
    result = review_endpoints(
        raw,
        raw["observations"],
        {sample["sample_id"]: [bound], other["sample_id"]: [claim(other, 170)]},
        {},
    )
    row = next(
        r for r in result["source_age_rows"] if r["sample_id"] == sample["sample_id"]
    )
    assert row["window"] is None
    assert row["status"] == "unavailable_or_outside_source_point_window"
    assert row["source_age"] == native_before
    assert ("age" in row["source_age"]) is point_present
    assert not any(
        r["sample_id"] == sample["sample_id"] for r in result["window_witnesses"]
    )
    assert any(
        r["sample_id"] == other["sample_id"] and r["window"] == 1
        for r in result["window_witnesses"]
    )


@pytest.mark.parametrize("point", [True, False, "150", float("nan"), float("inf")])
def test_invalid_point_never_supplies_a_source_window(point: object) -> None:
    assert (
        source_window(
            {
                "age": point,
                "ageyounger": 100,
                "ageolder": 200,
                "agetype": "Calendar years BP",
            }
        )
        is None
    )


def test_explicit_zero_is_observable_without_positive_endpoint_support() -> None:
    raw = frame()
    ages = {
        sample["sample_id"]: [claim(sample, point)]
        for sample, point in zip(raw["samples"][:3], (170, 150, 30), strict=True)
    }
    product = review_endpoints(raw, raw["observations"], ages, {})
    assert product["pairs"][0]["pattern"] == "older_only"
    younger = product["pairs"][0]["younger"]
    assert younger["observable_samples"] == 1
    assert len(younger["explicit_zero_observation_ids"]) == 1
    assert younger["positive_sample_ids"] == []


def test_different_chronologies_cannot_supply_the_two_endpoints() -> None:
    raw = frame()
    ages = {
        raw["samples"][0]["sample_id"]: [claim(raw["samples"][0], 30, model=9)],
        raw["samples"][2]["sample_id"]: [claim(raw["samples"][2], 170, model=10)],
    }
    result = review_endpoints(raw, raw["observations"], ages, {})
    assert result["pairs"] == []
    assert result["sites"][0]["pattern"] == "unresolved_no_same_profile_endpoint_pair"


def test_point_window_is_half_open_and_never_trims_crossing_intervals() -> None:
    assert source_window({"age": 100, "agetype": "Calendar years BP"}) == 1
    assert source_window({"age": 0, "agetype": "Calendar years BP"}) == 0
    assert source_window({"age": -7.4, "agetype": "Calendar years BP"}) is None
    assert (
        source_window(
            {
                "age": 74,
                "ageyounger": -10,
                "ageolder": 152,
                "agetype": "Calendar years BP",
            }
        )
        is None
    )


def test_age_owner_and_model_reference_cannot_drift() -> None:
    raw = frame()
    age = claim(raw["samples"][0], 30)
    age["dataset_id"] = "another-dataset"
    with pytest.raises(ValueError, match="owner"):
        review_endpoints(
            raw, raw["observations"], {raw["samples"][0]["sample_id"]: [age]}, {}
        )
    age = claim(raw["samples"][0], 30)
    age["chronology_id"] = "another-model"
    with pytest.raises(ValueError, match="model"):
        review_endpoints(
            raw, raw["observations"], {raw["samples"][0]["sample_id"]: [age]}, {}
        )


def test_coordinate_country_and_scientific_classes_are_not_inferred() -> None:
    raw = frame()
    result = review_endpoints(
        raw, raw["observations"], {}, {"neotoma:dataset:1": "review_decision_refused"}
    )
    assert result["sites"][0]["pattern"] == "unresolved_source_use"
    assert result["sites"][1]["pattern"] == "unresolved_no_same_profile_endpoint_pair"
    assert "unreviewed" in result["scope"]


def test_historical_mapping_is_exact_tuple_and_non_admitting(tmp_path: Path) -> None:
    row = {
        "source_native_id": 1403,
        "source_reported_name": "Hystrix",
        "source_unit": "NISP",
        "author_lookup_target": "Cerealia-t",
        "scientific_admission_allowed": False,
        "review_state": "needs_discussion",
    }
    document: dict[str, Any] = {
        "source_snapshot_id": "source",
        "scientific_admission_allowed": False,
        "rows": [row],
    }
    path = tmp_path / "policy.json"
    path.write_text(json.dumps(document))
    targets, raw = read_policy(path, sha256(path.read_bytes()).hexdigest(), "source")
    assert targets == {(1403, "Hystrix", "NISP"): "Cerealia-t"}
    assert raw == path.read_bytes()
    document["rows"].append(deepcopy(row))
    path.write_text(json.dumps(document))
    consistent, _ = read_policy(path, sha256(path.read_bytes()).hexdigest(), "source")
    assert consistent == targets
    document["rows"][1]["author_lookup_target"] = "Secale"
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="conflicting"):
        read_policy(path, sha256(path.read_bytes()).hexdigest(), "source")


def test_non_native_pollen_and_fractional_values_never_enter_direct_totals() -> None:
    raw = frame()
    row = raw["observations"][0]
    targets = {(3926, "Secale cereale", "NISP"): "Secale"}
    assert classify_occurrences(raw, targets)[0]["historical_count"] == 2
    row["numeric_status"] = "fractional"
    assert classify_occurrences(raw, targets)[0]["historical_count"] is None
    row["native_pollen_status"] = "not_literal_source_pollen"
    remaining = classify_occurrences(raw, targets)
    assert len(remaining) == 1
    assert remaining[0]["sample_id"] == raw["samples"][2]["sample_id"]


def test_window_coincidence_does_not_imply_same_sample_or_physical_horizon() -> None:
    raw = frame()
    for sample in raw["samples"][:2]:
        support = json.loads(sample["source_sample_support"])
        support["analysisunitid"] = {"present": True, "value": 201}
        sample["source_sample_support"] = json.dumps(support)
    other = {
        **raw["observations"][0],
        **{
            key: raw["samples"][1][key]
            for key in (
                "sample_id",
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
            )
        },
        "observation_id": "other-source-occurrence",
        "historical_lookup": "Cerealia-t",
    }
    raw["observations"].append(other)
    ages = {
        sample["sample_id"]: [claim(sample, point)]
        for sample, point in zip(raw["samples"][:3], (30, 40, 170), strict=True)
    }
    product = review_endpoints(raw, raw["observations"], ages, {})
    cell = product["pairs"][0]["younger"]
    assert cell["different_sample_codetection_within_window"] is True
    assert cell["same_sample_codetection_ids"] == []
    assert cell["same_native_analysis_unit_keys"] == [
        "neotoma:collection-unit:1/native-analysis-unit:201"
    ]
    assert cell["physical_horizon_status"] == "not_inferred_from_shared_window_or_depth"


def test_fragility_counts_native_records_not_the_reported_grain_value() -> None:
    raw = frame()
    raw["observations"][1]["historical_count"] = 100
    ages = {
        sample["sample_id"]: [claim(sample, point)]
        for sample, point in zip(raw["samples"][:3], (170, 150, 30), strict=True)
    }
    pair = review_endpoints(raw, raw["observations"], ages, {})["pairs"][0]
    assert pair["pattern"] == "both"
    assert pair["minimum_sample_disputes_to_remove_younger"] == 1
    assert pair["minimum_occurrence_record_disputes_to_remove_younger"] == 1
    assert pair["physical_horizon_and_lab_removal_status"].startswith("unresolved")


def test_ancient_only_model_retains_all_empty_declared_windows() -> None:
    raw = frame()
    ages = {
        sample["sample_id"]: [claim(sample, 14000)] for sample in raw["samples"][:3]
    }
    result = review_endpoints(raw, raw["observations"], ages, {})
    assert len(result["profile_windows"]) == 25
    assert all(row["sample_ids"] == [] for row in result["profile_windows"])
    assert result["pairs"] == []
    assert len(result["source_age_rows"]) == 4
    assert result["sites"][0]["pattern"] == "unresolved_no_same_profile_endpoint_pair"


@pytest.mark.parametrize("identity", [True, False, 1.0, 1947.0, "1", 0, -1, None])
def test_native_taxon_identity_cannot_alias_integer_lookup_or_unmatched_lead(
    identity: Any,
) -> None:
    raw = frame()
    raw["observations"] = [raw["observations"][0]]
    raw["observations"][0].update(
        source_taxon_id=identity,
        source_reported_name="source cereal",
        source_unit="NISP",
    )
    assert classify_occurrences(raw, {(1, "source cereal", "NISP"): "Secale"}) == []
    raw["observations"][0]["source_taxon_id"] = 1
    assert len(classify_occurrences(raw, {(1, "source cereal", "NISP"): "Secale"})) == 1
    raw["observations"][0]["source_taxon_id"] = 1947
    assert classify_occurrences(raw, {})[0]["historical_lookup"] == "unmatched"


def test_mixed_comparable_and_incomparable_claims_withhold_the_whole_model() -> None:
    raw = frame()
    first, second = raw["samples"][:2]
    first_claim = claim(first, 30)
    second_claim = deepcopy(first_claim)
    second_claim["chronology_claim_id"] = "incomparable-claim"
    second_claim["source_payload"]["agetype"] = "Radiocarbon years BP"
    older_claim = claim(second, 170)
    ages = {
        first["sample_id"]: [first_claim, second_claim, claim(first, 30, model=10)],
        second["sample_id"]: [older_claim, claim(second, 170, model=10)],
    }
    roster = tuple(
        {**row, "screen_status": "necessary_candidate"} for row in (first, second)
    )
    dataset = first["dataset_id"]
    source_samples = {
        sid: {"ages_present": True, "ages_null": False, "claims": rows}
        for sid, rows in ages.items()
    }
    wrapper = {
        "chronology": {
            "chronologyid": 9,
            "chronology": {"isdefault": False},
            "chroncontrols": [],
        }
    }
    alternative = {
        "chronology": {
            "chronologyid": 10,
            "chronology": {"isdefault": False},
            "chroncontrols": [],
        }
    }
    source = SourceReview(
        roster,
        {
            dataset: {
                "status": "permitted",
                "reason": None,
                "chronologies": {"present": True, "value": [wrapper, alternative]},
                "samples": source_samples,
            }
        },
        {},
        cast(NeotomaEvidence, Mock(spec=NeotomaEvidence)),
        (),
        (),
    )
    assert (
        next(
            row
            for row in build_review(source)["datasets"][0]["models"]
            if row["chronology_id"].endswith(":9")
        )["status"]
        == "ambiguous_whole_model"
    )
    inventory = {
        dataset: {
            "dataset_id": 1,
            "site_id": 1,
            "collection_unit_id": 1,
            "chronologies": {"present": True, "value": [wrapper, alternative]},
        }
    }
    decisions = source_decisions(roster, ages, inventory)
    ambiguous = next(
        row for row in decisions["decisions"] if row["chronology_id"].endswith(":9")
    )
    assert ambiguous["status"] == "ambiguous_source_model"
    assert all(
        row["window"] is None
        for row in decisions["memberships"]
        if row["chronology_id"].endswith(":9")
    )
    filtered, refusals = prequalify_historical_profiles(list(roster), ages)
    assert all(
        row["chronology_id"].endswith(":10")
        for rows in filtered.values()
        for row in rows
    )
    assert refusals[0]["ambiguous_samples"][0]["sample_id"] == first["sample_id"]
    product = review_endpoints(raw, raw["observations"], filtered, {})
    assert all(pair["chronology_id"].endswith(":10") for pair in product["pairs"])
    assert product["pairs"]
    direct = review_endpoints(raw, raw["observations"], ages, {})
    assert direct["model_profile_refusals"] == refusals
    assert direct["pairs"] == product["pairs"]
    assert all(pair["chronology_id"].endswith(":10") for pair in direct["pairs"])
    changed_owner = deepcopy(ages)
    changed_owner[first["sample_id"]][1]["source_payload"]["chronologyid"] = 11
    with pytest.raises(ValueError, match="model differs"):
        review_endpoints(raw, raw["observations"], changed_owner, {})
    reverse = {sid: list(reversed(rows)) for sid, rows in reversed(list(ages.items()))}
    assert prequalify_historical_profiles(list(reversed(roster)), reverse) == (
        filtered,
        refusals,
    )
