"""Keep distinct annulus identities when display radii are equal."""

from dataclasses import replace
import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    OptimizedLoveProfile,
    ValidationError,
    run_love,
)
from bijux_pollenomics_lra.resources.examples import load_love_example


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_duplicate_display_radii_have_distinct_aligned_ring_ids(
    method: str, tmp_path: Path
) -> None:
    local, regional, data, _ = load_love_example()
    rings = pd.DataFrame(
        {
            "inner": [150.0, 200.0, 250.0],
            "outer": [200.0, 250.0, 300.0],
            "mean": [200.0, 200.0, 275.0],
        }
    )
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * 0.8
    config = LoveConfig(
        method,
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        seed=42,
        retain_samples=True,
        ring_identity_profile="ordered-ring-id-v1",
        optimized_profile=(
            OptimizedLoveProfile.RING_TAXON_PRESERVING.value
            if method == "optimized"
            else OptimizedLoveProfile.DISQOVER_SOURCE.value
        ),
    )
    result = run_love(local, regional, data["ppes"], rings, config)
    legacy = run_love(
        local,
        regional,
        data["ppes"],
        rings,
        replace(config, ring_identity_profile="legacy-radius-v1"),
    )
    assert legacy.cover["mean"].index.tolist() == [200.0, 200.0]
    np.testing.assert_allclose(
        result.cover["mean"].to_numpy(), legacy.cover["mean"].to_numpy(), equal_nan=True
    )
    assert "ring_identity_profile" not in legacy.manifest.parameters
    assert result.cover["mean"].index.tolist() == ["ring_1", "ring_2"]
    geometry = result.auxiliary["ring_geometry"]
    assert geometry.index.tolist() == ["ring_1", "ring_2", "ring_3"]
    assert geometry["mean_m"].tolist() == [200.0, 200.0, 275.0]
    assert geometry["within_max_ring"].tolist() == [True, True, False]
    if method == "analytical":
        for key in (
            "Kreg",
            "Kloc",
            "valid_ring",
            "raw_mean_cell_status",
            "raw_outlier_draw_accounting",
        ):
            assert result.auxiliary[key].index.tolist() == ["ring_1", "ring_2"]
        assert result.outlier is not None and result.outlier.index.tolist() == [
            "ring_1",
            "ring_2",
        ]
    else:
        assert result.auxiliary["K"].index.tolist() == ["ring_1", "ring_2", "ring_3"]
        assert (
            result.auxiliary["optimizer_axis"]["ring_id"].tolist()
            == ["ring_1", "ring_2"] * 2
        )
        assert (
            result.objective_values is not None
            and result.objective_values.index.tolist() == ["ring_1", "ring_2"]
        )
    assert result.samples["cover"].shape[1] == 2
    output = result.write(tmp_path / method)
    contract = json.loads((output / "result_contract.json").read_text())
    assert contract["schema_version"] == "1.1.0"
    assert pd.read_csv(output / "cover_mean.csv")["ring_id"].tolist() == [
        "ring_1",
        "ring_2",
    ]
    assert pd.read_csv(output / "aux_ring_geometry.csv")["inner_m"].tolist() == [
        150.0,
        200.0,
        250.0,
    ]


def test_optimized_diagnostics_skip_an_unsupported_leading_ring(tmp_path: Path) -> None:
    local, regional, data, _ = load_love_example()
    rings = pd.DataFrame(
        {
            "inner": [150.0, 200.0, 250.0],
            "outer": [200.0, 250.0, 300.0],
            "mean": [200.0, 200.0, 275.0],
        }
    )
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * [0.0, 0.8, 0.8]
    config = LoveConfig(
        "optimized",
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        seed=42,
        optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value,
        ring_identity_profile="ordered-ring-id-v1",
    )
    result = run_love(local, regional, data["ppes"], rings, config)
    assert result.cover["mean"].index.tolist() == ["ring_1", "ring_2"]
    assert len(result.diagnostics) == 2
    assert result.auxiliary["optimizer_axis"]["ring_id"].tolist() == [
        "ring_2",
        "ring_2",
    ]
    assert result.auxiliary["optimizer_axis"]["repeat"].tolist() == [1, 2]
    output = result.write(tmp_path / "optimized")
    assert pd.read_csv(output / "aux_optimizer_axis.csv")["ring_id"].tolist() == [
        "ring_2",
        "ring_2",
    ]


@pytest.mark.parametrize("profile", [[], None, "unknown"])
def test_ring_identity_profile_requires_a_known_exact_string(profile: object) -> None:
    with pytest.raises(ValidationError, match="ring identity profile"):
        LoveConfig(
            "analytical", "lake", 300, 12.9, 2, ring_identity_profile=cast(Any, profile)
        )


@pytest.mark.parametrize(
    ("profile", "taxon"),
    [("ordered-ring-id-v1", "ring_id"), ("legacy-radius-v1", "index")],
)
def test_love_refuses_taxon_matching_serialized_ring_axis(
    profile: str, taxon: str, tmp_path: Path
) -> None:
    local, regional, data, rings = load_love_example()
    local = local.rename(columns={"Alnus": taxon})
    regional = regional.rename(columns={"Alnus": taxon})
    ppes = data["ppes"].copy()
    ppes.loc[ppes["Taxon"] == "Alnus", "Taxon"] = taxon
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        ring_identity_profile=profile,
    )
    result = run_love(local, regional, ppes, rings.iloc[8:10], config)
    destination = tmp_path / "love"
    with pytest.raises(ValueError, match="CSV index and data column labels"):
        result.write(destination)
    assert not destination.exists()
