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
