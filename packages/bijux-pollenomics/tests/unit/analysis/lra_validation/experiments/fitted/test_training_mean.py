"""Grouped training means retain reconstruction lineage without becoming fits."""

from copy import deepcopy
from itertools import permutations
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis.lra_validation import manifest_sha256
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    TRAINING_MEAN_METHOD,
    FittedSpatialExperimentSpec,
)
from bijux_pollenomics.analysis.lra_validation.experiments.training_mean_arithmetic import (
    exact_training_mean,
)
from bijux_pollenomics.analysis.lra_validation.experiments.fitted.training_mean import (
    predict_training_mean_target,
    training_mean_model,
)

from .test_model import fitted_fixture, payload


def test_training_mean_is_stable_across_group_insertion_orders() -> None:
    compositions = {
        "a": {"Alnus": 0.537953286539352, "Betula": 0.46204671346064796},
        "b": {"Alnus": 0.5350127410484735, "Betula": 0.4649872589515265},
        "c": {"Alnus": 0.5321696444880091, "Betula": 0.4678303555119908},
        "d": {"Alnus": 0.5441163831476545, "Betula": 0.45588361685234546},
        "e": {"Alnus": 0.5409879520452844, "Betula": 0.4590120479547156},
    }
    expected = exact_training_mean(compositions, ("Alnus", "Betula"))
    for order in permutations(compositions):
        reordered = {key: compositions[key] for key in order}
        assert exact_training_mean(reordered, ("Alnus", "Betula")) == expected


def test_grouped_training_mean_has_own_fold_lineage_and_model_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec, fold, fits, groups = fitted_fixture(tmp_path, monkeypatch)
    from bijux_pollenomics.analysis.lra_validation.experiments.fitted import (
        training_mean,
    )
    from bijux_pollenomics.analysis.lra_validation.experiments.prediction import (
        prepare_target_forward,
    )

    monkeypatch.setattr(training_mean, "prepare_target_forward", prepare_target_forward)
    baseline = cast(dict[str, Any], training_mean_model(spec, fold, fits, groups))
    row = cast(
        dict[str, Any],
        predict_training_mean_target(
            spec,
            spec.sites[-1],
            fold,
            fits,
            groups,
            baseline,
            input_root=tmp_path,
        ),
    )
    assert baseline["schema_version"] == "lra-grouped-outer-training-mean.v2"
    assert "training_admission" not in baseline and "training_admission" not in row
    assert baseline["method"] == row["method"] == TRAINING_MEAN_METHOD
    assert set(fold.train_record_ids).issubset(baseline["allowed_input_closure"])
    assert set(fold.test_record_ids).isdisjoint(baseline["allowed_input_closure"])
    assert row["vegetation_fraction"] == {
        "Alnus": pytest.approx(0.475),
        "Betula": pytest.approx(0.525),
    }
    assert row["baseline_model_sha256"] == manifest_sha256(baseline)
    assert "model_sha256" not in row and "fit_manifest" not in row

    changed_payload = payload(tmp_path)
    changed_payload["method"]["length_scale_km"] = 80
    changed_payload["method"]["ridge_penalty"] = 0.8
    changed_spec = FittedSpatialExperimentSpec(changed_payload)
    assert training_mean_model(changed_spec, fold, fits, groups) == baseline

    changed = deepcopy(baseline)
    changed["training_compositions"][next(iter(changed["training_compositions"]))] = {
        "Alnus": 0.1,
        "Betula": 0.9,
    }
    assert manifest_sha256(changed) != row["baseline_model_sha256"]
