"""Coordinate-bound supplied pollen draws in the actual series consumer."""

from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
    ValidationError,
    run_lra_series,
)
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import series
from bijux_pollenomics_lra.workflows.paired import run_lra as original_run_lra

PERCENT = "percentage-composition-v1"


def inputs() -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LRAConfig
]:
    local, regional, source, rings = load_love_example()
    local = pd.concat([local.iloc[:, :4]] * 2, ignore_index=True)
    regional = pd.concat([regional.iloc[:, :4]] * 2, ignore_index=True)
    local.iloc[:, 0] = [100, 200]
    regional.iloc[:, 0] = [200, 100]
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=2, stochastic=False, retain_samples=True),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=2,
            stochastic=False,
            retain_samples=True,
            local_draw_profile="shared-local-repeat-v1",
        ),
    )
    return local, regional, source["ppes"].iloc[:3].copy(), rings, config


def declarations() -> tuple[list[tuple[int, np.ndarray]], list[tuple[int, np.ndarray]]]:
    a = np.array([[20.0, 30.0, 50.0], [40.0, 30.0, 30.0]])
    b = np.array([[60.0, 20.0, 20.0], [50.0, 40.0, 10.0]])
    return [(200, b[None].copy()), (100, a[None].copy())], [
        (100, a.copy()),
        (200, b.copy()),
    ]


def test_coordinate_pairing_and_custody(monkeypatch: pytest.MonkeyPatch) -> None:
    local, regional, params, rings, config = inputs()
    rd, ld = declarations()
    kwargs: dict[str, Any] = {
        "input_ownership": "snapshot",
        "regional_pollen_draws_by_coordinate": rd,
        "regional_pollen_contract": PERCENT,
        "local_pollen_draws_by_coordinate": ld,
        "local_pollen_contract": PERCENT,
    }
    expected = run_lra_series(local, regional, params, rings, config, **kwargs)

    def mutate(*args: Any, **kw: Any) -> Any:
        for _, value in rd + ld:
            value[:] = 0
        return original_run_lra(*args, **kw)

    monkeypatch.setattr(series, "run_lra", mutate)
    actual = run_lra_series(local, regional, params, rings, config, **kwargs)
    assert actual.manifest.parameters["regional_pollen_contract"] == PERCENT
    for key in ("100", "200"):
        np.testing.assert_array_equal(
            actual.runs[key].regional.samples, expected.runs[key].regional.samples
        )
        pd.testing.assert_frame_equal(
            actual.runs[key].local.cover["mean"], expected.runs[key].local.cover["mean"]
        )
    first = actual.runs["100"].regional.samples
    second = actual.runs["200"].regional.samples
    assert first is not None and second is not None
    assert not np.array_equal(first, second)


def test_invalid_bindings_refused_before_any_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config = inputs()
    rd, _ = declarations()
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("model ran"))
    base: dict[str, Any] = {
        "input_ownership": "snapshot",
        "regional_pollen_contract": PERCENT,
    }
    for invalid in (
        [rd[0]],
        [rd[0], rd[0]],
        [(True, rd[0][1]), rd[1]],
        [(300, rd[0][1]), rd[1]],
    ):
        with pytest.raises(ValidationError):
            run_lra_series(
                local,
                regional,
                params,
                rings,
                config,
                regional_pollen_draws_by_coordinate=invalid,
                **base,
            )
    with pytest.raises(ValidationError, match="representation contract"):
        run_lra_series(
            local,
            regional,
            params,
            rings,
            config,
            input_ownership="snapshot",
            regional_pollen_draws_by_coordinate=rd,
        )
    with pytest.raises(ValidationError, match="snapshot ownership"):
        run_lra_series(
            local,
            regional,
            params,
            rings,
            config,
            regional_pollen_draws_by_coordinate=rd,
            regional_pollen_contract=PERCENT,
        )


def test_fixed_counts_and_persisted_contract(tmp_path: Any) -> None:
    import json

    local, regional, params, rings, config = inputs()
    local.iloc[:, 1:] = [5, 3, 0]
    regional.iloc[:, 1:] = [5, 3, 0]
    a = np.array([[5, 3, 0], [4, 4, 0]])
    b = np.array([[3, 5, 0], [2, 6, 0]])
    result = run_lra_series(
        local,
        regional,
        params,
        rings,
        config,
        input_ownership="snapshot",
        regional_pollen_draws_by_coordinate=[(100, a[None]), (200, b[None])],
        regional_pollen_contract="fixed-total-counts-v1",
        local_pollen_draws_by_coordinate=[(200, b), (100, a)],
        local_pollen_contract="fixed-total-counts-v1",
    )
    destination = result.write(tmp_path / "series")
    manifest = json.loads((destination / "run_manifest.json").read_text())
    assert manifest["parameters"]["regional_pollen_contract"] == "fixed-total-counts-v1"
    for key in ("100", "200"):
        assert (
            result.runs[key].manifest.parameters["local_pollen_contract"]
            == "fixed-total-counts-v1"
        )
    for key, draw in (("100", a), ("200", b)):
        child = json.loads(
            (destination / "samples" / key / "run_manifest.json").read_text()
        )
        assert (
            child["parameters"]["regional_pollen_contract"] == "fixed-total-counts-v1"
        )
        assert child["parameters"]["local_pollen_contract"] == "fixed-total-counts-v1"
        assert child["inputs"]["regional_pollen_draws"] == sha256_object(draw[None])
        assert child["inputs"]["local_pollen_draws"] == sha256_object(draw)
    first = result.runs["100"].regional.samples
    second = result.runs["200"].regional.samples
    assert first is not None and second is not None
    assert not np.array_equal(first, second)
    bad = b.copy()
    bad[0] = [2, 5, 1]
    with pytest.raises(ValidationError):
        run_lra_series(
            local,
            regional,
            params,
            rings,
            config,
            input_ownership="snapshot",
            regional_pollen_draws_by_coordinate=[(100, a[None]), (200, bad[None])],
            regional_pollen_contract="fixed-total-counts-v1",
        )


def test_exact_identity_refuses_same_float_different_rational() -> None:
    rd, _ = declarations()
    exact = Fraction(1, 10)
    assert float(exact) == 0.1 and exact.as_integer_ratio() != (0.1).as_integer_ratio()
    with pytest.raises(ValidationError, match="coordinates must match"):
        series._capture_coordinate_draws(
            [(0.1, rd[1][1]), rd[0]], [exact.as_integer_ratio(), (200, 1)], "regional"
        )
