"""Opt-in numerical support admission for analytical LOVE."""

from dataclasses import replace
import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RegionalDrawLoveConfig,
    RegionalCoverDrawSource,
    RevealsConfig,
    ValidationError,
    run_love,
    run_love_from_regional_draws,
    run_lra,
)
from bijux_pollenomics_lra.models.regional_draw_source import regional_parameter_sha256
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.reconstruction import analytical

PROFILE = "finite-positive-v1"


@pytest.mark.parametrize("invalid", [[], "unknown", None])
def test_profile_admission_rejects_invalid_values(invalid: Any) -> None:
    _, _, _, config = _inputs()
    with pytest.raises(ValidationError, match="Unknown analytical deposition profile"):
        replace(config, analytical_deposition_profile=cast(str, invalid))
    with pytest.raises(ValidationError, match="Unknown analytical deposition profile"):
        RegionalDrawLoveConfig(12.9, 1, analytical_deposition_profile=invalid)


def test_profile_cannot_be_selected_for_optimized_love() -> None:
    _, _, _, config = _inputs()
    with pytest.raises(ValidationError, match="requires analytical LOVE"):
        replace(config, method="optimized", analytical_deposition_profile=PROFILE)


def _inputs(
    outer: float = 40.0,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, LoveConfig]:
    pollen = pd.DataFrame({"coordinate": [0], "A": [5], "B": [5]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.03, 0.03],
        }
    )
    area = np.pi * (outer**2 - 11**2)
    rings = pd.DataFrame(
        {
            "inner": [11.0],
            "outer": [outer],
            "mean": [(11.0 + outer) / 2],
            "ring": [area],
            "terrestrial": [area],
        }
    )
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        20.0,
        1,
        distance_weighting="gpm neutral",
        repeats=1,
        stochastic=False,
    )
    return pollen, params, rings, config


def test_reversed_source_integration_is_refused_only_when_selected() -> None:
    pollen, params, rings, config = _inputs(15.0)
    raw = run_love(
        pollen, pollen, params, rings, config, regional_cover_draws=[[0.5, 0.5]]
    )
    assert (raw.auxiliary["Kloc"].to_numpy() < 0).all()
    assert "analytical_deposition_profile" not in config.as_dict()
    with pytest.raises(ValidationError, match="finite and positive"):
        run_love(
            pollen,
            pollen,
            params,
            rings,
            replace(config, analytical_deposition_profile=PROFILE),
            regional_cover_draws=[[0.5, 0.5]],
        )


def test_real_ordinary_geometry_and_paired_consumer_record_profile(
    tmp_path: Path,
) -> None:
    pollen, params, rings, config = _inputs()
    strict = replace(config, analytical_deposition_profile=PROFILE)
    direct = run_love(
        pollen, pollen, params, rings, strict, regional_cover_draws=[[0.5, 0.5]]
    )
    assert direct.manifest.parameters["analytical_deposition_profile"] == PROFILE
    assert (direct.auxiliary["Kloc"].to_numpy() > 0).all()
    assert "finite-positive-deposition" in direct.manifest.compatibility_mode
    output = direct.write(tmp_path / "analytical-love")
    saved = json.loads((output / "run_manifest.json").read_text())
    assert saved["parameters"]["analytical_deposition_profile"] == PROFILE
    assert "finite-positive-deposition" in saved["compatibility_mode"]
    paired = run_lra(
        pollen,
        pollen,
        params,
        rings,
        LRAConfig(
            RevealsConfig(
                "lake",
                300,
                distance_weighting="gpm neutral",
                iterations=1,
                stochastic=False,
            ),
            strict,
        ),
    )
    assert paired.local.manifest.parameters["analytical_deposition_profile"] == PROFILE
    assert "finite-positive-deposition" in paired.manifest.compatibility_mode


def test_paired_consumer_refuses_reversed_source_integration() -> None:
    pollen, params, rings, config = _inputs(15.0)
    paired_config = LRAConfig(
        RevealsConfig(
            "lake",
            300,
            distance_weighting="gpm neutral",
            iterations=1,
            stochastic=False,
        ),
        replace(config, analytical_deposition_profile=PROFILE),
    )
    with pytest.raises(ValidationError, match="finite and positive"):
        run_lra(pollen, pollen, params, rings, paired_config)


def test_regional_draw_consumer_records_profile() -> None:
    """Exercise declared synthetic draw identity, not bundle authentication."""
    pollen, params, rings, _ = _inputs()
    draws = np.array([[0.5, 0.5]])
    source = RegionalCoverDrawSource(
        values=draws,
        taxon_ids=("A", "B"),
        bin_id="bin",
        younger_bp=1250,
        older_bp=1750,
        draw_ids=(0,),
        regional_site_ids=("a", "b"),
        eligible_site_ids=("a", "b"),
        parent_manifest_sha256="a" * 64,
        draw_member_sha256="b" * 64,
        selected_tensor_sha256=sha256_object(draws),
        diagnostic_prefix=True,
        regional_parameter_sha256=regional_parameter_sha256(
            ("A", "B"), params["ppe"].to_numpy(), params["fallspeed"].to_numpy()
        ),
    )
    config = RegionalDrawLoveConfig(
        20.0, 1, repeats=1, stochastic=False, analytical_deposition_profile=PROFILE
    )
    result = run_love_from_regional_draws(
        pollen, source, params, rings, config, local_site_id="a", local_sample_id="x"
    )
    assert result.manifest.parameters["analytical_deposition_profile"] == PROFILE
    assert "finite-positive-deposition" in result.manifest.compatibility_mode


@pytest.mark.parametrize("invalid", [0.0, -1.0, np.nan, np.inf])
def test_invalid_factor_is_refused(
    invalid: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    pollen, params, rings, config = _inputs()
    monkeypatch.setattr(analytical, "DispersalFactorK", lambda *_args: invalid)
    with pytest.raises(ValidationError, match="finite and positive"):
        run_love(
            pollen,
            pollen,
            params,
            rings,
            replace(config, analytical_deposition_profile=PROFILE),
            regional_cover_draws=[[0.5, 0.5]],
        )


@pytest.mark.parametrize("lost", ["local", "regional", "division"])
def test_positive_products_and_correction_cannot_disappear(
    lost: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    pollen, params, rings, config = _inputs()

    def factor(*args: object) -> float:
        regional = args[-1] == 100_000
        if lost == "local":
            return 1.0 if regional else 5e-324
        if lost == "regional":
            return 5e-324 if regional else 1.0
        return 5e-324 if regional else 2.0

    monkeypatch.setattr(analytical, "DispersalFactorK", factor)
    draw = [[1.0, 0.0]] if lost == "division" else [[0.5, 0.5]]
    with pytest.raises(ValidationError, match="numerically unresolved"):
        run_love(
            pollen,
            pollen,
            params,
            rings,
            replace(config, analytical_deposition_profile=PROFILE),
            regional_cover_draws=draw,
        )
