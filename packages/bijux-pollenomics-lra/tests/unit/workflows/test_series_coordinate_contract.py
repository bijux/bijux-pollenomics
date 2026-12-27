"""A numerical pairing key is not itself a scientific coordinate contract."""

from dataclasses import replace
import json
from pathlib import Path

import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
    SeriesCoordinateAxis,
    SeriesCoordinateContract,
    run_lra_series,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import series


def _inputs() -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LRAConfig
]:
    local, regional, params, rings = load_love_example()
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=4, stochastic=True, retain_samples=True),
        LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=True),
        seed=42,
    )
    return local, regional, params["ppes"], rings, config


def _contract() -> SeriesCoordinateContract:
    axis = SeriesCoordinateAxis("age", "year", "calendar-bp-1950", "bin-set-1")
    return SeriesCoordinateContract(axis, axis, "decision-1")


def test_declared_contract_is_retained_in_actual_series_manifest() -> None:
    result = run_lra_series(*_inputs(), coordinate_contract=_contract())
    assert result.runs
    assert result.manifest.parameters["series_coordinate_contract"] == {
        "profile": "declared-coordinate-compatibility-v1",
        "local": {
            "kind": "age",
            "unit": "year",
            "reference": "calendar-bp-1950",
            "support": "bin-set-1",
        },
        "regional": {
            "kind": "age",
            "unit": "year",
            "reference": "calendar-bp-1950",
            "support": "bin-set-1",
        },
        "decision_id": "decision-1",
    }


@pytest.mark.parametrize(
    "field,value",
    [("kind", "depth"), ("unit", "cm"), ("reference", "other"), ("support", "other")],
)
def test_different_axis_meanings_refused_before_model(
    field: str, value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    contract = _contract()
    other = replace(contract.regional, **{field: value})
    if field == "kind":
        other = replace(other, unit="cm")
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("model ran"))
    with pytest.raises(ValidationError):
        run_lra_series(
            *_inputs(), coordinate_contract=replace(contract, regional=other)
        )


def test_different_supported_depth_units_refused_before_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local = SeriesCoordinateAxis("depth", "m", "datum", "support")
    regional = replace(local, unit="cm")
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("model ran"))
    with pytest.raises(ValidationError, match="incompatible"):
        run_lra_series(
            *_inputs(),
            coordinate_contract=SeriesCoordinateContract(local, regional, "decision"),
        )


@pytest.mark.parametrize(
    "contract",
    [
        SeriesCoordinateContract(
            SeriesCoordinateAxis("age", "year", " ", "support"),
            SeriesCoordinateAxis("age", "year", " ", "support"),
            "decision",
        ),
        SeriesCoordinateContract(
            SeriesCoordinateAxis("unknown", "year", "ref", "support"),
            SeriesCoordinateAxis("unknown", "year", "ref", "support"),
            "decision",
        ),
        SeriesCoordinateContract(
            SeriesCoordinateAxis("age", "year", "ref", "support"),
            SeriesCoordinateAxis("age", "year", "ref", "support"),
            "",
        ),
    ],
)
def test_invalid_declarations_refused(contract: SeriesCoordinateContract) -> None:
    with pytest.raises(ValidationError):
        run_lra_series(*_inputs(), coordinate_contract=contract)


def test_legacy_numeric_only_contract_preserves_matching_and_provenance() -> None:
    local, regional, params, rings, config = _inputs()
    local = local.rename(columns={local.columns[0]: "depth_cm"})
    regional = regional.rename(columns={regional.columns[0]: "age_bp"})
    legacy = run_lra_series(local, regional, params, rings, config)
    explicit = run_lra_series(
        local, regional, params, rings, config, coordinate_contract=None
    )
    assert legacy.runs.keys() == explicit.runs.keys()
    assert (
        legacy.manifest.scientific_identity() == explicit.manifest.scientific_identity()
    )
    assert "series_coordinate_contract" not in legacy.manifest.parameters
    named = run_lra_series(
        local, regional, params, rings, config, coordinate_contract="numeric-only-v1"
    )
    assert named.runs.keys() == legacy.runs.keys()
    for key in named.runs:
        assert (
            named.runs[key].manifest.scientific_identity()
            == legacy.runs[key].manifest.scientific_identity()
        )
    assert named.manifest.parameters["series_coordinate_contract"] == {
        "profile": "numeric-only-v1"
    }
    with pytest.raises(ValidationError, match="Unknown"):
        run_lra_series(
            local, regional, params, rings, config, coordinate_contract="other"
        )


def test_compatible_depth_axis_is_admitted() -> None:
    axis = SeriesCoordinateAxis("depth", "m", "core-datum-1", "sample-levels-1")
    contract = SeriesCoordinateContract(axis, axis, "decision-2")
    result = run_lra_series(*_inputs(), coordinate_contract=contract)
    assert result.manifest.parameters["series_coordinate_contract"]["local"] == {
        "kind": "depth",
        "unit": "m",
        "reference": "core-datum-1",
        "support": "sample-levels-1",
    }


def test_matching_declaration_does_not_override_numeric_pairing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config = _inputs()
    local[local.columns[0]] = 1
    regional[regional.columns[0]] = 2
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("model ran"))
    with pytest.raises(ValidationError, match="coordinates do not match"):
        run_lra_series(
            local, regional, params, rings, config, coordinate_contract=_contract()
        )


def test_written_series_binds_declared_contract_to_content_identity(
    tmp_path: Path,
) -> None:
    result = run_lra_series(*_inputs(), coordinate_contract=_contract())
    saved = result.write(tmp_path / "series")
    manifest = json.loads((saved / "run_manifest.json").read_text())
    assert (
        manifest["parameters"]["series_coordinate_contract"]["decision_id"]
        == "decision-1"
    )
    parameters = result.manifest.as_dict()["parameters"]
    parameters["series_coordinate_contract"]["decision_id"] = "different"
    result.manifest = replace(result.manifest, parameters=parameters)
    refused = tmp_path / "changed"
    with pytest.raises(ValueError, match="series computation content"):
        result.write(refused)
    assert not refused.exists()
