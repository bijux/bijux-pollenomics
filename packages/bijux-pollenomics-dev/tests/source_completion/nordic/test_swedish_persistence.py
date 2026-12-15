"""Check matched Swedish persistence and explicit source-bound refusals."""

from copy import deepcopy
import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.swedish_persistence import (
    INPUTS,
    ROOT,
    TRAINING_INPUT,
    compare,
    reconcile_training_rosters,
    retained_comparison,
)

REPOSITORY = Path(__file__).resolve().parents[5]


@pytest.fixture
def inputs() -> list[dict[str, Any]]:
    return [
        json.loads(gzip.decompress((REPOSITORY / ROOT / name).read_bytes()))
        for name in INPUTS
        if name != TRAINING_INPUT
    ]


def test_retained_matched_site_denominators_and_mae() -> None:
    result = retained_comparison(REPOSITORY)
    assert result["prepared_training_roster"] == {
        "training_profiles": 81,
        "prediction_rows": 153,
        "candidate_bins": 54,
        "refused_bins": 3,
    }
    assert result["matched_count"] == 48
    assert result["matched_by_site"] == {"13338": 19, "28869": 18, "28872": 11}
    assert result["site_macro_mae_fraction"]["persistence"] == pytest.approx(
        0.007900147334414846
    )
    assert result["site_macro_mae_fraction"][
        "inverse_distance_squared"
    ] == pytest.approx(0.028888340679366315)
    assert len(result["records"]) == 54
    sites = result["site_mae_fraction"]
    for method, value in result["site_macro_mae_fraction"].items():
        assert value == pytest.approx(sum(row[method] for row in sites.values()) / 3)
    for method, delta in result["site_macro_persistence_minus_spatial"].items():
        assert delta == pytest.approx(
            result["site_macro_mae_fraction"]["persistence"]
            - result["site_macro_mae_fraction"][method]
        )
    for row in result["records"]:
        assert row["older_bin"] == row["younger_bin"] + 1


def test_missing_older_support_and_unmatched_predictions_remain_visible(
    inputs: list[dict[str, Any]],
) -> None:
    outcomes, predictions, metadata = deepcopy(inputs)
    del outcomes["SE:13338"]["1"]
    result = compare(outcomes, predictions, metadata)
    target = next(
        r
        for r in result["records"]
        if r["site_id"] == "13338" and r["younger_bin"] == 0
    )
    assert target["status"] == "missing_adjacent_older_bin"
    assert "losses" not in target
    missing = next(
        r
        for r in result["records"]
        if r["site_id"] == "13338" and r["younger_bin"] == 1
    )
    assert missing["status"] == "missing_target_bin"
    assert len(result["records"]) == 54
    negative = next(
        r
        for r in result["records"]
        if r["site_id"] == "13338" and r["younger_bin"] == -1
    )
    assert negative["status"] == "incomplete_spatial_prediction_support"


def test_site_without_predictions_keeps_zero_matched_count(
    inputs: list[dict[str, Any]],
) -> None:
    outcomes, predictions, metadata = deepcopy(inputs)
    predictions["predictions"] = [
        row for row in predictions["predictions"] if row["site_id"] != "13338"
    ]
    result = compare(outcomes, predictions, metadata)
    assert result["matched_by_site"]["13338"] == 0
    assert "13338" not in result["site_mae_fraction"]
    assert len([row for row in result["records"] if row["site_id"] == "13338"]) == 21


def test_tied_counts_have_zero_persistence_loss(inputs: list[dict[str, Any]]) -> None:
    outcomes, predictions, metadata = deepcopy(inputs)
    outcomes["SE:13338"]["1"] = deepcopy(outcomes["SE:13338"]["0"])
    result = compare(outcomes, predictions, metadata)
    target = next(
        r
        for r in result["records"]
        if r["site_id"] == "13338" and r["younger_bin"] == 0
    )
    assert target["losses"]["persistence"] == 0


@pytest.mark.parametrize(
    "mutation",
    ["denominator", "group", "leakage", "duplicate", "same_site", "unlisted_bin"],
)
def test_invalid_identity_denominator_or_leakage_is_refused(
    inputs: list[dict[str, Any]], mutation: str
) -> None:
    outcomes, predictions, metadata = deepcopy(inputs)
    if mutation == "denominator":
        outcomes["SE:13338"]["0"]["closed_nisp"] += 1
    elif mutation == "group":
        metadata["sites"][0]["group_id"] = "neotoma-site:other"
    elif mutation == "leakage":
        predictions["predictions"][0]["target_pollen_counts_read"] = True
    elif mutation == "duplicate":
        predictions["predictions"].append(deepcopy(predictions["predictions"][0]))
    elif mutation == "same_site":
        row = predictions["predictions"][0]
        row["training_site_ids"].append(f"neotoma:site:{row['site_id']}")
    else:
        predictions["predictions"][0]["bin_id"] = 999
    with pytest.raises(ValueError):
        compare(outcomes, predictions, metadata)


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_owner",
        "extra_owner",
        "missing_prediction",
        "duplicate_prediction",
        "missing_refusal",
        "extra_refusal",
        "target_leakage",
        "group_alias",
        "bad_denominator",
        "duplicate_owner",
        "record_alias",
        "wrong_country",
    ],
)
def test_prepared_training_roster_rejects_inconsistent_evidence(
    inputs: list[dict[str, Any]],
    mutation: str,
) -> None:
    _, predictions, metadata = deepcopy(inputs)
    training = json.loads(
        gzip.decompress((REPOSITORY / ROOT / TRAINING_INPUT).read_bytes())
    )
    profile = next(iter(training.values()))
    if mutation == "missing_owner":
        predictions["predictions"][0]["training_site_ids"].pop()
    elif mutation == "extra_owner":
        predictions["predictions"][0]["training_site_ids"].append("neotoma:site:999999")
    elif mutation == "missing_prediction":
        predictions["predictions"].pop()
    elif mutation == "duplicate_prediction":
        predictions["predictions"].append(deepcopy(predictions["predictions"][0]))
    elif mutation == "missing_refusal":
        predictions["refusals"].pop()
    elif mutation == "extra_refusal":
        predictions["refusals"].append(deepcopy(predictions["refusals"][0]))
    elif mutation == "target_leakage":
        profile["site_id"] = profile["group_id"] = "neotoma:site:13338"
        profile["record_id"] = "neotoma-site:neotoma:site:13338"
        key = next(iter(training))
        training["DK:neotoma:site:13338"] = training.pop(key)
    elif mutation == "group_alias":
        profile["group_id"] = "neotoma:site:013338"
    elif mutation == "bad_denominator":
        profile["bins"]["0"]["closed_nisp"] += 1
    elif mutation == "duplicate_owner":
        training["duplicate"] = deepcopy(profile)
    elif mutation == "record_alias":
        profile["record_id"] = "neotoma-site:wrong"
    else:
        profile["country"] = "SE"
    with pytest.raises(ValueError):
        reconcile_training_rosters(training, predictions, metadata)


def test_retained_training_bytes_are_bound_before_reconciliation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = Path.read_bytes
    training_path = REPOSITORY / ROOT / TRAINING_INPUT

    def changed(path: Path) -> bytes:
        raw = original(path)
        return raw + b"changed" if path == training_path else raw

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="Retained Swedish input identity differs"):
        retained_comparison(REPOSITORY)
