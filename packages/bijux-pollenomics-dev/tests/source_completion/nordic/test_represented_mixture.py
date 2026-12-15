"""Exact represented mixture checks keep source and numerical limits explicit."""

from copy import deepcopy
from fractions import Fraction
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.represented_mixture import (
    check_represented_mixtures,
    mixture_requests,
)


def prediction() -> dict[str, Any]:
    return {
        "target_site_id": "site-a",
        "bin_id": 0,
        "method": "training_mean",
        "taxon_axis": ["A", "B"],
        "training_group_ids": ["one", "two", "unused"],
        "prediction_fractions": {"A": 0.5, "B": 0.5},
        "baseline_contributors": {
            "weight_sum": 2.0,
            "contributors": [
                {
                    "group_id": "one",
                    "unnormalized_weight": 1.0,
                    "closed_composition": {"A": 0.25, "B": 0.75},
                },
                {
                    "group_id": "two",
                    "unnormalized_weight": 1.0,
                    "closed_composition": {"A": 0.75, "B": 0.25},
                },
            ],
        },
    }


def checker(value: str | None) -> Path:
    if not value:
        pytest.skip("compiled represented mixture checker is not configured")
    return Path(value)


def test_represented_mixture_checks_every_taxon_and_weight_sum() -> None:
    row = prediction()
    before = deepcopy(row)
    assert check_represented_mixtures(
        [row],
        checker(os.environ.get("BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER")),
        tolerance=Fraction(0),
    ) == (1, 3)
    assert row == before


def test_checker_refuses_changed_output_and_denominator() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER"))
    for field in ("output", "denominator", "weight"):
        row = prediction()
        if field == "output":
            row["prediction_fractions"]["A"] = 0.6
        elif field == "denominator":
            row["baseline_contributors"]["weight_sum"] = 3.0
        else:
            row["baseline_contributors"]["contributors"][0]["unnormalized_weight"] = 0.5
        with pytest.raises(ValueError, match="checker refused"):
            check_represented_mixtures([row], binary, tolerance=Fraction(1, 1000))


@pytest.mark.parametrize(
    "mutation", ["group", "axis", "negative", "nan", "ridge", "zero_denominator"]
)
def test_mixture_rejects_unowned_or_invalid_inputs(mutation: str) -> None:
    row = prediction()
    if mutation == "group":
        row["baseline_contributors"]["contributors"][0]["group_id"] = "unknown"
    elif mutation == "axis":
        del row["baseline_contributors"]["contributors"][0]["closed_composition"]["A"]
    elif mutation == "negative":
        row["baseline_contributors"]["contributors"][0]["unnormalized_weight"] = -1
    elif mutation == "nan":
        row["prediction_fractions"]["A"] = float("nan")
    elif mutation == "ridge":
        row["method"] = "ridge"
    else:
        row["baseline_contributors"]["weight_sum"] = 0
    with pytest.raises(ValueError):
        mixture_requests(row, Fraction(1, 1000))


def test_duplicate_prediction_identity_is_refused() -> None:
    row = prediction()
    with pytest.raises(ValueError, match="duplicated"):
        check_represented_mixtures(
            [row, deepcopy(row)], Path("unused"), tolerance=Fraction(0)
        )
