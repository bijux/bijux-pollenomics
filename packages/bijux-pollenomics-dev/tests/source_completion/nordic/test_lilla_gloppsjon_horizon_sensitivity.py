"""Equal-sample weighting remains distinct from time support."""

from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.lilla_gloppsjon_horizon_sensitivity import (
    target_vectors,
)


def test_constant_composition_is_invariant_to_unequal_counts() -> None:
    pooled, equal = target_vectors([{"a": 1, "b": 3}, {"a": 10, "b": 30}], ("a", "b"))
    assert pooled == equal == {"a": Fraction(1, 4), "b": Fraction(3, 4)}


def test_equal_sample_and_pooled_weights_answer_distinct_questions() -> None:
    pooled, equal = target_vectors([{"a": 9, "b": 1}, {"a": 0, "b": 2}], ("a", "b"))
    assert pooled == {"a": Fraction(3, 4), "b": Fraction(1, 4)}
    assert equal == {"a": Fraction(9, 20), "b": Fraction(11, 20)}


def test_unequal_hypothetical_duration_is_not_equal_sample_weighting() -> None:
    _, equal = target_vectors([{"a": 10, "b": 0}, {"a": 0, "b": 10}], ("a", "b"))
    # A declared 1:3 duration is a hypothetical control, not a source claim.
    duration_weighted = {"a": Fraction(1, 4), "b": Fraction(3, 4)}
    assert equal == {"a": Fraction(1, 2), "b": Fraction(1, 2)}
    assert equal != duration_weighted


@pytest.mark.parametrize(
    "samples",
    [[], [{"a": 0, "b": 0}], [{"a": True, "b": 1}], [{"a": 1}], [{"a": -1, "b": 2}]],
)
def test_unsupported_samples_do_not_enter_either_target(
    samples: list[dict[str, int]],
) -> None:
    with pytest.raises(ValueError):
        target_vectors(samples, ("a", "b"))


def test_donor_tokens_keep_site_and_dataset_ownership(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gzip
    import json

    from bijux_pollenomics_dev.source_completion.nordic import (
        lilla_gloppsjon_horizon_sensitivity as module,
    )

    profile = (
        tmp_path
        / "docs/report/regions/nordic/sambosjon-direct-pollen/inputs/training.json.gz"
    )
    profile.parent.mkdir(parents=True)
    training = {
        "FI:neotoma:site:4": {"bins": {"0": {"sample_ids": ["neotoma:sample:1"]}}},
        "SE:7": {"bins": {"0": {"sample_ids": ["2"]}}},
    }
    with gzip.open(profile, "wt", encoding="utf-8") as stream:
        json.dump(training, stream)
    rows: list[dict[str, Any]] = [
        {
            "sample_id": "neotoma:sample:1",
            "country_code": "FI",
            "site_id": "neotoma:site:4",
            "dataset_id": "neotoma:dataset:6",
            "source_thickness": None,
            "source_depth": None,
        },
        {
            "sample_id": "neotoma:sample:2",
            "country_code": "SE",
            "site_id": "neotoma:site:5",
            "dataset_id": "neotoma:dataset:7",
            "source_thickness": 1,
            "source_depth": 3,
        },
    ]
    monkeypatch.setattr(module, "_read_rows", lambda path: rows)
    manifest = {"surfaces": {"samples": {"parts": [{"path": "samples.json"}]}}}
    result = module.donor_thickness_inventory(tmp_path, manifest, {0})
    assert result == {
        "profile_keys": 2,
        "sample_tokens": 2,
        "qualified_sample_tokens": 1,
        "bare_sample_tokens": 1,
        "missing_source_thickness": 1,
        "missing_source_depth": 1,
    }
    rows[1]["dataset_id"] = "neotoma:dataset:8"
    with pytest.raises(ValueError, match="owner differ"):
        module.donor_thickness_inventory(tmp_path, manifest, {0})


def test_retained_frozen_support_and_donor_owners() -> None:
    from bijux_pollenomics_dev.source_completion.nordic.lilla_gloppsjon_horizon_sensitivity import (
        compare,
    )

    repository = Path(__file__).resolve().parents[5]
    result = compare(repository)
    assert result["sample_count"] == 84
    assert result["bin_count"] == 23
    assert result["target_source_thickness_missing"] == 86
    assert result["donor_profile"] == {
        "profile_keys": 84,
        "sample_tokens": 5162,
        "qualified_sample_tokens": 4940,
        "bare_sample_tokens": 222,
        "missing_source_thickness": 4317,
        "missing_source_depth": 81,
    }
    assert result["mean_mae"]["training_mean"]["equal_sample"] == pytest.approx(
        0.016234284003060845, abs=1e-15
    )
    assert result["mean_mae"]["nearest_site"]["pooled"] == pytest.approx(
        0.02000035045203762, abs=1e-15
    )
    assert max(result["bins"], key=lambda row: row["target_tv"])["bin_id"] == 18


def test_nearest_bin_zero_donor_keeps_source_claims_distinct() -> None:
    from bijux_pollenomics.analysis.lra_validation.spatial.configuration import (
        distance_km,
    )
    from bijux_pollenomics_dev.source_completion.lilla_gloppsjon_direct_pollen import (
        RELATIONAL,
        _protocol,
        _training,
    )
    from bijux_pollenomics_dev.source_completion.lilla_gloppsjon_direct_pollen_scoring import (
        _verify_scoring_inputs,
    )
    from bijux_pollenomics_dev.source_completion.nordic.lilla_gloppsjon_horizon_sensitivity import (
        FREEZE_SHA256,
        STUDY,
    )
    from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import _read_rows
    from bijux_pollenomics_dev.source_completion.sambosjon_direct_pollen import (
        _coordinate,
    )

    root = Path(__file__).resolve().parents[5]
    study = root / STUDY
    _, metadata, predictions, manifest = _verify_scoring_inputs(
        root, study / "inputs", study / "frozen", FREEZE_SHA256
    )
    protocol, _ = _protocol(root)
    training = _training(root, protocol)
    eligible = {
        name: row
        for name, row in training.items()
        if "0" in row["bins"] and row["bins"]["0"]["closed_nisp"] > 0
    }
    target = _coordinate(metadata["coordinate"])
    nearest = min(
        eligible,
        key=lambda name: distance_km(_coordinate(eligible[name]["coordinate"]), target),
    )
    assert nearest == "NO:neotoma:site:26123"
    donor = eligible[nearest]
    assert donor["dataset_ids"] == ["neotoma:dataset:45329"]
    bin_zero = donor["bins"]["0"]
    sample_ids = set(bin_zero["sample_ids"])
    assert sample_ids == {"neotoma:sample:389420", "neotoma:sample:389421"}
    prediction = next(
        row
        for row in predictions["predictions"]
        if row["bin_id"] == 0 and row["method"] == "nearest_site"
    )
    assert prediction["fractions"] == {
        taxon: count / bin_zero["closed_nisp"]
        for taxon, count in bin_zero["counts"].items()
    }
    sample_rows = [
        row
        for part in manifest["surfaces"]["samples"]["parts"]
        for row in _read_rows(root / RELATIONAL / part["path"])
        if row["sample_id"] in sample_ids
    ]
    assert {row["sample_id"] for row in sample_rows} == sample_ids
    assert {row["source_depth"] for row in sample_rows} == {1166, 1174}
    assert all(row["source_thickness"] is None for row in sample_rows)
    assert {row["collection_unit_id"] for row in sample_rows} == {
        "neotoma:collection-unit:32175"
    }
    units = [
        row
        for part in manifest["surfaces"]["collection_units"]["parts"]
        for row in _read_rows(root / RELATIONAL / part["path"])
        if row["collection_unit_id"] == "neotoma:collection-unit:32175"
    ]
    assert len(units) == 1
    assert units[0]["source_payload"]["handle"] == "OTTMOR"
    assert units[0]["source_payload"]["colldate"] == "1999-08-12"
    claims = [
        row
        for part in manifest["surfaces"]["age_claims"]["parts"]
        for row in _read_rows(root / RELATIONAL / part["path"])
        if row["subject_id"] in sample_ids
    ]
    assert len(claims) == 6
    assert {row["chronology_id"] for row in claims} == {
        f"neotoma:chronology:32175:{number}" for number in (29542, 29543, 29544)
    }
    assert {(row["subject_id"], row["chronology_id"]) for row in claims} == {
        (sample_id, f"neotoma:chronology:32175:{number}")
        for sample_id in sample_ids
        for number in (29542, 29543, 29544)
    }
    assert all(
        row["source_age_younger"] is None and row["source_age_older"] is None
        for row in claims
    )
