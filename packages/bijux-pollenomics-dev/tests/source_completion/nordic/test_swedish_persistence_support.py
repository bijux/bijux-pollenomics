"""Check persistence scores and impossible-support accounting on one shared roster."""

import math
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.swedish_persistence import (
    METHODS,
    OWNERS,
    compare,
)


def test_support_dispositions_and_hellinger_share_the_matched_roster() -> None:
    """Zero predicted mass matters only where a positive count is observed."""
    axis = [f"taxon:{index}" for index in range(31)]
    a, b, c = axis[:3]
    older = dict.fromkeys(axis, 0)
    older[a] = 10
    younger = dict.fromkeys(axis, 0)
    younger[b] = younger[c] = 5
    outcomes: dict[str, Any] = {f"SE:{site}": {} for site in OWNERS}
    outcomes["SE:13338"] = {
        "0": {"counts": younger, "closed_nisp": 10},
        "1": {"counts": older, "closed_nisp": 10},
    }
    metadata = {
        "country": "SE",
        "sites": [
            {
                "site_id": site,
                "group_id": group,
                "candidate_bin_ids": ["0", "1"] if site == "13338" else [],
            }
            for site, group in OWNERS.items()
        ],
    }
    predictions = []
    for method in METHODS:
        fractions = dict.fromkeys(axis, 0.0)
        if method == "training_mean":
            fractions.update({a: 0.5, b: 0.25, c: 0.25})
        else:
            fractions.update({b: 0.5, c: 0.5})
        predictions.append(
            {
                "site_id": "13338",
                "bin_id": 0,
                "method": method,
                "training_site_ids": ["neotoma:site:999"],
                "target_pollen_counts_read": False,
                "fractions": fractions,
            }
        )
    result = compare(
        outcomes, {"axis": axis, "country": "SE", "predictions": predictions}, metadata
    )
    assert result["matched_count"] == 1
    row = next(row for row in result["records"] if row["status"] == "matched")
    persistence = row["score_details"]["persistence"]
    assert persistence["zero_probability_positive_count"] is True
    assert persistence["zero_probability_positive_count_taxa"] == 2
    assert persistence["count_conditioned_deviance"] is None
    assert persistence["hellinger_distance"] == pytest.approx(1.0)
    nearest = row["score_details"]["nearest_site"]
    assert nearest["zero_probability_positive_count"] is False
    assert nearest["zero_probability_positive_count_taxa"] == 0
    assert nearest["count_conditioned_deviance"] == pytest.approx(0.0)
    assert nearest["hellinger_distance"] == pytest.approx(0.0)
    mean = row["score_details"]["training_mean"]
    assert mean["count_conditioned_deviance"] is not None
    assert mean["hellinger_distance"] == pytest.approx(math.sqrt(1 - math.sqrt(0.5)))
    assert result["score_support_by_site"]["13338"]["persistence"] == {
        "matched_bins": 1,
        "zero_probability_positive_count_bins": 1,
        "zero_probability_positive_count_taxon_cells": 2,
    }
    assert result["score_support_by_site"]["28869"]["persistence"]["matched_bins"] == 0
    assert result["site_macro_hellinger_distance"]["persistence"] == pytest.approx(1.0)


def test_hellinger_macro_weights_sites_not_bins() -> None:
    """Two represented sites with unequal bin counts receive equal site weight."""
    axis = [f"taxon:{index}" for index in range(31)]
    a, b = axis[:2]
    first, second = dict.fromkeys(axis, 0), dict.fromkeys(axis, 0)
    first[a], second[b] = 10, 10

    def entry(counts: dict[str, int]) -> dict[str, object]:
        return {"counts": counts, "closed_nisp": 10}

    outcomes = {
        "SE:13338": {"0": entry(second), "1": entry(first)},
        "SE:28869": {"0": entry(first), "1": entry(first), "2": entry(first)},
        "SE:28872": {},
    }
    rosters = {"13338": ["0", "1"], "28869": ["0", "1", "2"], "28872": []}
    metadata = {
        "country": "SE",
        "sites": [
            {"site_id": site, "group_id": group, "candidate_bin_ids": rosters[site]}
            for site, group in OWNERS.items()
        ],
    }
    prediction = {
        "axis": axis,
        "country": "SE",
        "predictions": [
            {
                "site_id": site,
                "bin_id": bin_id,
                "method": method,
                "training_site_ids": ["neotoma:site:999"],
                "target_pollen_counts_read": False,
                "fractions": {taxon: float(taxon == a) for taxon in axis},
            }
            for site, bin_ids in (("13338", (0,)), ("28869", (0, 1)))
            for bin_id in bin_ids
            for method in METHODS
        ],
    }
    result = compare(outcomes, prediction, metadata)
    assert result["matched_count"] == 3
    assert result["site_hellinger_distance"]["13338"]["persistence"] == pytest.approx(
        1.0
    )
    assert result["site_hellinger_distance"]["28869"]["persistence"] == pytest.approx(
        0.0
    )
    assert result["site_macro_hellinger_distance"]["persistence"] == pytest.approx(0.5)


def _single_side_inputs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Create a small declared population with a single supplied target bin."""
    axis = [f"taxon:{index}" for index in range(31)]
    counts = dict.fromkeys(axis, 0)
    counts[axis[0]] = 3
    outcomes: dict[str, Any] = {f"SE:{site}": {} for site in OWNERS}
    outcomes["SE:13338"]["0"] = {"counts": counts, "closed_nisp": 3}
    metadata = {
        "country": "SE",
        "sites": [
            {
                "site_id": site,
                "group_id": group,
                "candidate_bin_ids": ["0", "1"] if site == "13338" else [],
            }
            for site, group in OWNERS.items()
        ],
    }
    prediction = {"axis": axis, "country": "SE", "predictions": []}
    return outcomes, prediction, metadata


@pytest.mark.parametrize("present_bin", ["0", "1"])
@pytest.mark.parametrize(
    "invalid", ["axis", "negative", "noninteger", "boolean", "denominator", "null"]
)
def test_each_present_bin_is_validated_when_counterpart_is_missing(
    present_bin: str, invalid: str
) -> None:
    outcomes, prediction, metadata = _single_side_inputs()
    item = outcomes["SE:13338"].pop("0")
    outcomes["SE:13338"][present_bin] = item
    axis = prediction["axis"]
    if invalid == "axis":
        item["counts"].pop(axis[-1])
    elif invalid == "negative":
        item["counts"][axis[0]] = -1
    elif invalid == "noninteger":
        item["counts"][axis[0]] = 2.5
    elif invalid == "boolean":
        item["counts"][axis[0]] = True
    elif invalid == "denominator":
        item["closed_nisp"] = 4
    else:
        outcomes["SE:13338"][present_bin] = None
    with pytest.raises(ValueError):
        compare(outcomes, prediction, metadata)


def test_missing_and_zero_total_are_distinct_per_side() -> None:
    outcomes, prediction, metadata = _single_side_inputs()
    result = compare(outcomes, prediction, metadata)
    first = next(row for row in result["records"] if row["younger_bin"] == 0)
    assert (
        first["status"],
        first["target_observation_status"],
        first["older_observation_status"],
    ) == ("missing_adjacent_older_bin", "positive_total", "missing")
    value = outcomes["SE:13338"].pop("0")
    value["counts"] = dict.fromkeys(prediction["axis"], 0)
    value["closed_nisp"] = 0
    outcomes["SE:13338"]["1"] = value
    result = compare(outcomes, prediction, metadata)
    first = next(row for row in result["records"] if row["younger_bin"] == 0)
    assert (
        first["status"],
        first["target_observation_status"],
        first["older_observation_status"],
    ) == ("missing_target_bin", "missing", "zero_total")
    outcomes["SE:13338"]["0"] = value.copy()
    result = compare(outcomes, prediction, metadata)
    first = next(row for row in result["records"] if row["younger_bin"] == 0)
    assert first["status"] == "zero_closed_pollen_total"
    assert (
        first["target_observation_status"]
        == first["older_observation_status"]
        == "zero_total"
    )


def test_invalid_later_bin_is_refused_before_any_score(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One invalid later owner cannot cause an earlier score to be evaluated."""
    from bijux_pollenomics_dev.source_completion.nordic import (
        swedish_persistence as owner,
    )

    outcomes, prediction, metadata = _single_side_inputs()
    outcomes["SE:13338"]["1"] = {
        "counts": dict(outcomes["SE:13338"]["0"]["counts"]),
        "closed_nisp": 3,
    }
    metadata["sites"][2]["candidate_bin_ids"] = ["0"]
    outcomes["SE:28872"]["0"] = None
    fractions = {
        taxon: float(index == 0) for index, taxon in enumerate(prediction["axis"])
    }
    prediction["predictions"] = [
        {
            "site_id": "13338",
            "bin_id": 0,
            "method": method,
            "training_site_ids": ["neotoma:site:999"],
            "target_pollen_counts_read": False,
            "fractions": fractions,
        }
        for method in METHODS
    ]

    def fail_if_scored(*args: object, **kwargs: object) -> None:
        raise AssertionError("score must not run before all bins validate")

    monkeypatch.setattr(owner, "score_pollen", fail_if_scored)
    with pytest.raises(ValueError, match="bin must be an object"):
        compare(outcomes, prediction, metadata)


def test_scores_use_validated_count_copies_after_caller_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A scoring callback cannot alter the admitted count values in later use."""
    from bijux_pollenomics.analysis.lra_validation.metrics import score_pollen
    from bijux_pollenomics_dev.source_completion.nordic import (
        swedish_persistence as owner,
    )

    outcomes, prediction, metadata = _single_side_inputs()
    outcomes["SE:13338"]["1"] = {
        "counts": dict(outcomes["SE:13338"]["0"]["counts"]),
        "closed_nisp": 3,
    }
    fractions = {
        taxon: float(index == 0) for index, taxon in enumerate(prediction["axis"])
    }
    prediction["predictions"] = [
        {
            "site_id": "13338",
            "bin_id": 0,
            "method": method,
            "training_site_ids": ["neotoma:site:999"],
            "target_pollen_counts_read": False,
            "fractions": fractions,
        }
        for method in METHODS
    ]
    expected = compare(outcomes, prediction, metadata)
    score = score_pollen

    def mutate_source(*args: Any, **kwargs: Any) -> Any:
        outcomes["SE:13338"]["0"]["counts"][prediction["axis"][0]] = -999
        return score(*args, **kwargs)

    monkeypatch.setattr(owner, "score_pollen", mutate_source)
    assert compare(outcomes, prediction, metadata) == expected
