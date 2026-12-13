"""Exercise declared Swedish outer-training scale and source identity."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as subject

ROOT = Path(__file__).resolve().parents[4]
FAMILY = ROOT / "docs/report/pollen-reconstruction/swedish-direct-pollen"


def _inputs() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    config = json.loads((FAMILY / "config.json").read_text())
    training = {
        key: json.loads((FAMILY / "prepared" / f"dataset-{key}.json").read_text())
        for key in ("53995", "54001")
    }
    return config, training


def test_training_pair_scale_matches_retained_coordinates_and_excludes_target() -> None:
    config, training = _inputs()
    scale, evidence = subject._training_scale(config, "19913", training)
    assert scale == pytest.approx(26.84265666404254, abs=1e-11)
    assert evidence["training_dataset_ids"] == ["53995", "54001"]
    assert evidence["training_site_ids"] == ["28869", "28872"]
    assert evidence["target_dataset_id"] == "19913"
    config["sites"]["19913"]["latitude"] = 10.0
    changed, _ = subject._training_scale(config, "19913", training)
    assert changed == scale


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "target_in_training",
        "group",
        "coordinate",
        "site",
        "zero_distance",
        "zero_antimeridian",
        "zero_pole",
        "rule",
        "ridge",
        "training_zeros",
        "target_zeros",
    ],
)
def test_training_scale_rejects_ambiguous_or_wrong_source(mutation: str) -> None:
    config, training = _inputs()
    config, training = deepcopy(config), deepcopy(training)
    if mutation == "missing":
        training.pop("53995")
    elif mutation == "target_in_training":
        training["19913"] = training.pop("53995")
    elif mutation == "group":
        training["53995"]["group_id"] = training["54001"]["group_id"]
    elif mutation == "coordinate":
        training["53995"]["latitude"] += 1
    elif mutation == "site":
        training["53995"]["site_id"] = "wrong-site"
    elif mutation == "zero_distance":
        config["sites"]["53995"]["latitude"] = training["53995"]["latitude"] = training[
            "54001"
        ]["latitude"]
        config["sites"]["53995"]["longitude"] = training["53995"]["longitude"] = (
            training["54001"]["longitude"]
        )
    elif mutation in {"zero_antimeridian", "zero_pole"}:
        latitude = 0.0 if mutation == "zero_antimeridian" else 90.0
        for key, longitude in (("53995", -180.0), ("54001", 180.0)):
            config["sites"][key]["latitude"] = training[key]["latitude"] = latitude
            config["sites"][key]["longitude"] = training[key]["longitude"] = longitude
    elif mutation == "rule":
        config["fixed_clr_rbf"]["distance_scale"] = "target distance"
    elif mutation == "ridge":
        config["fixed_clr_rbf"]["ridge_penalty"] = 1.0
    elif mutation == "training_zeros":
        config["fixed_clr_rbf"]["training_zero_handling"] = "none"
    else:
        config["fixed_clr_rbf"]["target_zero_handling"] = "half count"
    with pytest.raises(ValueError):
        subject._training_scale(config, "19913", training)


def test_prediction_replays_correct_scale_and_refuses_substitution(
    tmp_path: Path,
) -> None:
    config, training = _inputs()
    config["common_age_bin_ids"] = [3]
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config))
    (tmp_path / "prepared").mkdir()
    for key, value in training.items():
        (tmp_path / "prepared" / f"dataset-{key}.json").write_text(json.dumps(value))
    target = tmp_path / "prepared/dataset-19913.json"
    assert not target.exists()
    subject.predict("19913", tmp_path, config_path)
    assert not target.exists()
    saved = json.loads((tmp_path / "predictions/site-13338.json").read_text())
    assert saved["schema_version"] == "swedish-direct-pollen-held-out-predictions.v2"
    assert saved["evidence_posture"] == "prior_exposed_development_not_confirmatory"
    fit = next(row for row in saved["fit_records"] if row["method"] == "clr_rbf_ridge")
    assert fit["length_scale_km"] == pytest.approx(26.84265666404254, abs=1e-11)
    profiles = {
        **training,
        "19913": json.loads((FAMILY / "prepared/dataset-19913.json").read_text()),
    }
    subject._validate_saved_fitted_predictions(saved, profiles, "19913")
    changed = deepcopy(saved)
    next(row for row in changed["fit_records"] if row["method"] == "clr_rbf_ridge")[
        "length_scale_km"
    ] = 932.7967733485327
    with pytest.raises(ValueError, match="training-scale replay"):
        subject._validate_saved_fitted_predictions(changed, profiles, "19913")
    changed = deepcopy(saved)
    next(
        row for row in changed["predictions"] if row["candidate_id"] == "clr_rbf_ridge"
    )["predicted_fractions"]["Alnus"] = 0.0
    with pytest.raises(ValueError, match="training-scale replay"):
        subject._validate_saved_fitted_predictions(changed, profiles, "19913")


def test_prediction_refuses_noncanonical_declared_taxa(tmp_path: Path) -> None:
    config, training = _inputs()
    config["closed_taxa"].reverse()
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config))
    (tmp_path / "prepared").mkdir()
    for key, value in training.items():
        (tmp_path / "prepared" / f"dataset-{key}.json").write_text(json.dumps(value))
    with pytest.raises(ValueError, match="canonical order"):
        subject.predict("19913", tmp_path, config_path)
    assert not (tmp_path / "predictions").exists()


def test_scoring_refuses_historical_prediction_without_training_scale_provenance(
    tmp_path: Path,
) -> None:
    (tmp_path / "prepared").mkdir()
    (tmp_path / "predictions").mkdir()
    for dataset in subject.DATASETS:
        shutil.copyfile(
            FAMILY / "prepared" / f"dataset-{dataset}.json",
            tmp_path / "prepared" / f"dataset-{dataset}.json",
        )
    shutil.copyfile(
        FAMILY / "predictions/site-13338.json", tmp_path / "predictions/site-13338.json"
    )
    with pytest.raises(ValueError, match="Historical Swedish predictions"):
        subject.score(tmp_path)
    assert not (tmp_path / "scores.csv").exists()


@pytest.fixture(scope="module")
def complete_predictions(tmp_path_factory: pytest.TempPathFactory) -> Path:
    workdir = tmp_path_factory.mktemp("swedish-predictions")
    (workdir / "prepared").mkdir()
    for dataset in subject.DATASETS:
        shutil.copyfile(
            FAMILY / "prepared" / f"dataset-{dataset}.json",
            workdir / "prepared" / f"dataset-{dataset}.json",
        )
    for dataset in subject.DATASETS:
        subject.predict(dataset, workdir, FAMILY / "config.json")
    return workdir


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_bin",
        "duplicate",
        "baseline",
        "missing_method",
        "empty_taxa",
        "absent_taxa",
        "missing_taxa",
        "duplicate_taxa",
        "reordered_taxa",
    ],
)
def test_scoring_refuses_incomplete_or_substituted_predictions(
    tmp_path: Path, complete_predictions: Path, mutation: str
) -> None:
    shutil.copytree(complete_predictions / "prepared", tmp_path / "prepared")
    shutil.copytree(complete_predictions / "predictions", tmp_path / "predictions")
    path = tmp_path / "predictions/site-13338.json"
    saved = json.loads(path.read_text())
    if mutation == "missing_bin":
        saved["predictions"] = [
            row for row in saved["predictions"] if row["bin_id"] != 3
        ]
        saved["fit_records"] = [
            row for row in saved["fit_records"] if row["bin_id"] != 3
        ]
    elif mutation == "duplicate":
        saved["predictions"].append(saved["predictions"][0])
    elif mutation == "missing_method":
        saved["predictions"] = [
            row for row in saved["predictions"] if row["candidate_id"] != "nearest_site"
        ]
        saved["fit_records"] = [
            row for row in saved["fit_records"] if row["method"] != "nearest_site"
        ]
    elif mutation == "empty_taxa":
        saved["predictions"][0]["taxon_denominator"] = []
    elif mutation == "absent_taxa":
        del saved["predictions"][0]["taxon_denominator"]
    elif mutation == "missing_taxa":
        saved["predictions"][0]["taxon_denominator"].pop()
    elif mutation == "duplicate_taxa":
        saved["predictions"][0]["taxon_denominator"].append(
            saved["predictions"][0]["taxon_denominator"][0]
        )
    elif mutation == "reordered_taxa":
        saved["predictions"][0]["taxon_denominator"].reverse()
    else:
        rows = saved["predictions"]
        nearest = next(
            row
            for row in rows
            if row["bin_id"] == 3 and row["candidate_id"] == "nearest_site"
        )
        baseline = next(
            row
            for row in rows
            if row["bin_id"] == 3 and row["candidate_id"] == "training_mean"
        )
        assert baseline["predicted_fractions"] != nearest["predicted_fractions"]
        baseline["predicted_fractions"] = nearest["predicted_fractions"]
    path.write_text(json.dumps(saved))
    with pytest.raises(
        ValueError, match="roster differs|baseline differs|taxon denominator differs"
    ):
        subject.score(tmp_path)
    assert not (tmp_path / "scores.csv").exists()


def test_scoring_accepts_complete_source_predictions(
    tmp_path: Path, complete_predictions: Path
) -> None:
    shutil.copytree(complete_predictions / "prepared", tmp_path / "prepared")
    shutil.copytree(complete_predictions / "predictions", tmp_path / "predictions")
    subject.score(tmp_path)
    assert (tmp_path / "scores.csv").exists()
