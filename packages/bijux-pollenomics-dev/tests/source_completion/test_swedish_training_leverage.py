"""Check the two-donor identity against the actual current Swedish producer."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import Fold, ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.spatial import (
    SiteCoordinate,
    SpatialConfig,
    fit_spatial_model,
)
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics.analysis.lra_validation.spatial.model import FittedSpatialModel
from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as producer
from bijux_pollenomics_dev.source_completion.swedish_training_leverage import (
    diagnose_two_donor_leverage,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
FAMILY = ROOT / "docs/report/pollen-reconstruction/swedish-direct-pollen"


def test_retained_three_folds_replay_actual_fits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_bytes = (FAMILY / "config.json").read_bytes()
    assert (
        sha256(config_bytes).hexdigest()
        == "9e330aec087180acb11638f544e773f53b6ffc1444da4e4d9840e53ad1849fd0"
    )
    config = json.loads(config_bytes)
    config_path = tmp_path / "config.json"
    config_path.write_bytes(config_bytes)
    manifest_sha256 = producer.prepare(
        ROOT / "data/neotoma/raw/neotoma_pollen_dataset_downloads",
        tmp_path,
        config_path,
    )
    prepared = tmp_path / "prepared"
    hashes = {
        "19913": "fad881f64fae9fcf632854068274375f4f842398cfe2255ba71b68e9a6335d79",
        "53995": "7ff0ce9286983ab726e6fb9bcd95df3cf393ef0df7efde81a79b78d2c3fd92e5",
        "54001": "3231eb8ca83f99b3ecdeca8eb8aacc7f60c4bbf2547dca2c0e2c23a98e98b520",
    }
    for identity in ("19913", "53995", "54001"):
        data = (FAMILY / "prepared" / f"dataset-{identity}.json").read_bytes()
        assert sha256(data).hexdigest() == hashes[identity]
        assert (prepared / f"dataset-{identity}.json").read_bytes() == data
    actual_fit = fit_spatial_model
    fitted: list[FittedSpatialModel] = []

    def capture(*args: Any, **kwargs: Any) -> FittedSpatialModel:
        model = actual_fit(*args, **kwargs)
        fitted.append(model)
        return model

    monkeypatch.setattr(producer, "fit_spatial_model", capture)
    checked = 0
    for dataset_id in ("19913", "53995", "54001"):
        fitted.clear()
        target_profile = prepared / f"dataset-{dataset_id}.json"
        withheld = target_profile.rename(tmp_path / target_profile.name)
        try:
            producer.predict(
                dataset_id, tmp_path, config_path, manifest_sha256=manifest_sha256
            )
        finally:
            withheld.rename(target_profile)
        target = config["sites"][dataset_id]
        output = json.loads(
            (tmp_path / "predictions" / f"site-{target['site_id']}.json").read_text()
        )
        assert (
            output["evidence_posture"] == "prior_exposed_development_not_confirmatory"
        )
        coordinate = SiteCoordinate(target["latitude"], target["longitude"])
        for model in fitted:
            result = diagnose_two_donor_leverage(
                model, target_group_id=target["group_id"], coordinate=coordinate
            )
            assert sum(result.weights) == pytest.approx(1, abs=1e-15)
            assert result.maximum_fraction_difference < 1e-12
            assert result.model_sha256 == model.model_sha256
            checked += 1
        assert len(fitted) == 13
        if dataset_id == "19913":
            assert fitted[0].config.length_scale_km == pytest.approx(
                26.84265666404254, abs=1e-11
            )
            with pytest.raises(ValidationRefusal, match="identity"):
                replace(
                    fitted[0],
                    config=replace(fitted[0].config, length_scale_km=932.796773),
                )
    assert checked == 39
    assert sha256(config_path.read_bytes()).digest() == sha256(config_bytes).digest()


def test_symmetric_midpoint_and_signed_extrapolation() -> None:
    coordinates = {"a": SiteCoordinate(0, 0), "b": SiteCoordinate(0, 10)}
    fold = Fold("fold", ("r1", "r2"), ("r3",), ("a", "b"), ("target",))
    model = fit_spatial_model(
        fold,
        {"a": {"x": 0.8, "y": 0.2}, "b": {"x": 0.2, "y": 0.8}},
        coordinates,
        config=SpatialConfig(
            distance_km(coordinates["a"], coordinates["b"]), 0.01, "test"
        ),
        input_ids=("r1", "r2"),
        dependency_graph={"r1": (), "r2": ()},
    )
    middle = diagnose_two_donor_leverage(
        model, target_group_id="target", coordinate=SiteCoordinate(0, 5)
    )
    outside = diagnose_two_donor_leverage(
        model, target_group_id="target", coordinate=SiteCoordinate(0, -5)
    )
    assert middle.weights == pytest.approx((0.5, 0.5), abs=1e-14)
    assert outside.weights[0] > 1 and outside.weights[1] < 0
    assert outside.maximum_fraction_difference < 1e-12
    with pytest.raises(ValidationRefusal):
        diagnose_two_donor_leverage(
            model, target_group_id="a", coordinate=SiteCoordinate(0, 5)
        )
