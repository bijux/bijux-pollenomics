"""Experiment-owned observations cannot be overridden by template draws."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra_validation import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.experiments import (
    prepare_fitted_spatial_predictions,
    prepare_local_pollen_predictions,
    prepare_spatial_block_local_pollen_predictions,
)
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    FittedSpatialExperimentSpec,
    LocalPollenSpec,
    SpatialBlockLocalPollenSpec,
)

from .fitted.test_admission import block_local_payload
from .fitted.test_model import payload as fitted_payload
from .test_assimilation import local_payload


@pytest.mark.parametrize(
    "factory,spec_type,prepare",
    [
        (local_payload, LocalPollenSpec, prepare_local_pollen_predictions),
        (
            block_local_payload,
            SpatialBlockLocalPollenSpec,
            prepare_spatial_block_local_pollen_predictions,
        ),
        (
            fitted_payload,
            FittedSpatialExperimentSpec,
            prepare_fitted_spatial_predictions,
        ),
    ],
)
@pytest.mark.parametrize(
    "field,value",
    [
        ("local_pollen_draws", [[100, 900], [100, 900]]),
        ("local_pollen_contract", "fixed-total-counts-v1"),
        ("regional_pollen_draws", [[[100, 900], [100, 900]]]),
        ("regional_pollen_contract", "fixed-total-counts-v1"),
        ("joint_ppe_draws", [[1, 1], [1, 1]]),
    ],
)
def test_experiment_rejects_competing_draws_before_execution(
    tmp_path: Path, factory, spec_type, prepare, field: str, value: object
) -> None:
    inputs = tmp_path / "inputs"
    payload = factory(inputs)
    assert spec_type(payload).template() == payload["request_template"]
    payload["request_template"]["configuration"][field] = value
    with pytest.raises(ValidationRefusal, match=field):
        prepare(
            payload,
            input_root=inputs,
            cache_root=tmp_path / "cache",
            destination=tmp_path / "product",
        )
    assert not (tmp_path / "product").exists()
    assert not (tmp_path / "cache").exists()


def test_real_local_assimilation_uses_observed_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.batches.execution import _THREAD_CONTROLS

    for name in _THREAD_CONTROLS:
        monkeypatch.setenv(name, "1")
    inputs = tmp_path / "inputs"
    product = prepare_local_pollen_predictions(
        local_payload(inputs),
        input_root=inputs,
        cache_root=tmp_path / "cache",
        destination=tmp_path / "product",
    )
    assert json.loads((product.directory / "failures.json").read_text()) == []
    predictions = json.loads((product.directory / "predictions.json").read_text())
    row = next(item for item in predictions if item["record_id"] == "p01")
    assert row["observed_pollen_count"] == {"Alnus": 600, "Betula": 400}
    assert row["observed_local_pollen_source"]["record_id"] == "p01"
