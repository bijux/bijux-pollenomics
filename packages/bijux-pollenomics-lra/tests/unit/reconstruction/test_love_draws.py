from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NotRequired, TypedDict

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    RegionalDrawLoveConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.regional_draw_source import (
    RegionalCoverDrawSource,
    regional_parameter_sha256,
)
from bijux_pollenomics_lra.models.validation import (
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
)
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import (
    run_love,
    run_love_from_regional_draws,
)


class DrawSourceInputs(TypedDict):
    values: np.ndarray
    taxon_ids: tuple[str, ...]
    bin_id: str
    younger_bp: float
    older_bp: float
    draw_ids: tuple[int, ...]
    regional_site_ids: tuple[str, ...]
    eligible_site_ids: tuple[str, ...]
    parent_manifest_sha256: str
    draw_member_sha256: str
    selected_tensor_sha256: str
    diagnostic_prefix: NotRequired[bool]
    regional_parameter_sha256: NotRequired[str]


def _invalid_draw_source(values: Mapping[str, object]) -> RegionalCoverDrawSource:
    constructor: Callable[..., RegionalCoverDrawSource] = RegionalCoverDrawSource
    return constructor(**values)


def _love_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    local, regional, params, rings = load_love_example()
    return local, regional, params["ppes"], rings


def test_draw_only_love_preserves_numerics_without_placeholder_pollen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.models.validation import frame as original_frame
    from bijux_pollenomics_lra.workflows import local as local_workflow

    frame_names: list[str] = []

    def track_frame(value: object, name: str) -> pd.DataFrame:
        frame_names.append(name)
        return original_frame(value, name)

    monkeypatch.setattr(local_workflow, "frame", track_frame)
    local, regional, params, rings = _love_inputs()
    supported_rings = rings.iloc[8:11].copy(deep=True)
    draws = np.full((2, 10), 0.1)
    source = RegionalCoverDrawSource(
        values=draws,
        taxon_ids=tuple(local.columns[1:]),
        bin_id="bin-50",
        younger_bp=1250,
        older_bp=1750,
        draw_ids=(0, 1),
        regional_site_ids=("site-a", "site-b"),
        eligible_site_ids=("site-a", "site-b"),
        parent_manifest_sha256="a" * 64,
        draw_member_sha256="b" * 64,
        selected_tensor_sha256=sha256_object(draws),
        diagnostic_prefix=True,
        regional_parameter_sha256=regional_parameter_sha256(
            tuple(local.columns[1:]),
            params["ppe"].to_numpy(),
            params["fallspeed"].to_numpy(),
        ),
    )
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        3,
        distance_weighting="gpm neutral",
        fall_speed_profile=LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
        repeats=2,
        stochastic=False,
        retain_samples=True,
    )
    draw_config = RegionalDrawLoveConfig(
        local_basin_diameter_m=12.9,
        max_ring=3,
        repeats=2,
        stochastic=False,
        retain_samples=True,
    )
    historical = run_love(
        local,
        regional,
        params,
        supported_rings,
        config,
        regional_cover_draws=draws,
    )
    draw_only = run_love_from_regional_draws(
        local,
        source,
        params,
        supported_rings,
        draw_config,
        local_site_id="site-a",
        local_sample_id="sample-a",
    )
    indexed = params.set_index("Taxon")
    indexed.insert(0, "note", list(reversed(indexed.index)))
    reordered = indexed[["fallspeed", "note", "ppe", "ppe.error"]]
    indexed_result = run_love_from_regional_draws(
        local,
        source,
        indexed,
        supported_rings,
        draw_config,
        local_site_id="site-a",
        local_sample_id="sample-a",
    )
    reordered_result = run_love_from_regional_draws(
        local,
        source,
        reordered,
        supported_rings,
        draw_config,
        local_site_id="site-a",
        local_sample_id="sample-a",
    )
    np.testing.assert_array_equal(
        indexed_result.samples["cover"], draw_only.samples["cover"]
    )
    np.testing.assert_array_equal(
        reordered_result.samples["cover"], draw_only.samples["cover"]
    )
    conflicting = indexed.assign(species=list(reversed(indexed.index)))
    with pytest.raises(ValidationError, match="conflicts"):
        run_love_from_regional_draws(
            local,
            source,
            conflicting,
            supported_rings,
            draw_config,
            local_site_id="site-a",
            local_sample_id="sample-a",
        )
    assert "draw_only_params" in frame_names
    np.testing.assert_array_equal(
        draw_only.samples["cover"], historical.samples["cover"]
    )
    text_params = params.copy(deep=True)
    for name in ("ppe", "fallspeed"):
        text_params[name] = text_params[name].map(str)
    text_result = run_love_from_regional_draws(
        local,
        source,
        text_params,
        supported_rings,
        draw_config,
        local_site_id="site-a",
        local_sample_id="sample-a",
    )
    np.testing.assert_array_equal(
        text_result.samples["cover"], draw_only.samples["cover"]
    )
    text_params.loc[text_params.index[0], "ppe"] = "not-a-number"
    with pytest.raises(ValidationError):
        run_love_from_regional_draws(
            local,
            source,
            text_params,
            supported_rings,
            draw_config,
            local_site_id="site-a",
            local_sample_id="sample-a",
        )
    np.testing.assert_array_equal(
        draw_only.auxiliary["Kreg"].to_numpy(),
        historical.auxiliary["Kreg"].to_numpy(),
    )
    assert "regional_pollen" not in draw_only.manifest.inputs
    assert "regional_basin_type" not in draw_only.manifest.parameters
    assert "regional_basin_diameter_m" not in draw_only.manifest.parameters
    assert draw_only.manifest.inputs["regional_cover_draws"] == sha256_object(draws)
    assert (
        draw_only.manifest.parameters["regional_draw_source"]["draw_member_sha256"]
        == "b" * 64
    )
    assert draw_only.manifest.parameters["regional_cohort_overlap"] is True
    assert source.values.flags.writeable is False
    with pytest.raises(ValueError):
        source.values.flags.writeable = True
    draws[0, 0] = 0.9
    assert source.values[0, 0] == 0.1
    regional.iloc[0, 1:] = regional.iloc[0, 1:] + 1
    changed_placeholder = run_love(
        local,
        regional,
        params,
        supported_rings,
        config,
        regional_cover_draws=source.values,
    )
    np.testing.assert_array_equal(
        draw_only.samples["cover"], changed_placeholder.samples["cover"]
    )
    assert (
        historical.manifest.inputs["regional_pollen"]
        != changed_placeholder.manifest.inputs["regional_pollen"]
    )
    with pytest.raises(ValidationError, match="Regional pollen is required"):
        run_love(
            local, None, params, supported_rings, config, regional_cover_draws=draws
        )
    with pytest.raises(ValidationError, match="Draw-only LOVE requires"):
        run_love(
            local,
            None,
            params,
            supported_rings,
            config,
            regional_cover_draws=source.values,
            _draw_source=source,
        )
    with pytest.raises(ValidationError, match="Regional pollen is required"):
        LOVEr(
            local,
            None,
            {
                "ppes": params,
                "fall_speed_profile": LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
            },
            supported_rings,
            3,
            repeats=2,
            regional_cover_draws=source.values,
        )
    with pytest.raises(ValidationError, match="PPE rows"):
        run_love_from_regional_draws(
            local,
            source,
            params.iloc[::-1],
            supported_rings,
            draw_config,
            local_site_id="site-a",
            local_sample_id="sample-a",
        )
    with pytest.raises(ValidationError, match="repeat count"):
        run_love_from_regional_draws(
            local,
            source,
            params,
            supported_rings,
            RegionalDrawLoveConfig(
                local_basin_diameter_m=12.9,
                max_ring=3,
                repeats=3,
                stochastic=False,
            ),
            local_site_id="site-a",
            local_sample_id="sample-a",
        )


def test_regional_draw_source_refuses_invalid_counts_axes_and_digests() -> None:
    draws = np.full((2, 2), 0.5)
    values: DrawSourceInputs = {
        "values": draws,
        "taxon_ids": ("A", "B"),
        "bin_id": "bin-50",
        "younger_bp": 1250,
        "older_bp": 1750,
        "draw_ids": (0, 1),
        "regional_site_ids": ("one", "two"),
        "eligible_site_ids": ("one", "two"),
        "parent_manifest_sha256": "a" * 64,
        "draw_member_sha256": "b" * 64,
        "selected_tensor_sha256": sha256_object(draws),
        "diagnostic_prefix": True,
    }
    for change in (
        {"draw_ids": (1, 0)},
        {"draw_ids": (False, True)},
        {"younger_bp": False},
        {"younger_bp": "invalid"},
        {"taxon_ids": ("A", "A")},
        {"eligible_site_ids": ("two", "one")},
        {"selected_tensor_sha256": "0" * 64},
        {"draw_member_sha256": "invalid"},
        {"values": np.full((2, 2), 0.25)},
        {"values": np.array([[0.5, np.nan], [0.5, 0.5]])},
        {"diagnostic_prefix": False},
    ):
        with pytest.raises(ValidationError):
            _invalid_draw_source(values | change)


def test_draw_only_publication_profile_uses_all_1000_draws(tmp_path: Path) -> None:
    local, _, params, rings = _love_inputs()
    draws = np.full((1000, 10), 0.1)
    common: DrawSourceInputs = {
        "values": draws,
        "taxon_ids": tuple(local.columns[1:]),
        "bin_id": "bin-50",
        "younger_bp": 1250,
        "older_bp": 1750,
        "draw_ids": tuple(range(1000)),
        "regional_site_ids": ("site-a", "site-b"),
        "eligible_site_ids": ("site-a", "site-b"),
        "parent_manifest_sha256": "a" * 64,
        "draw_member_sha256": "b" * 64,
        "selected_tensor_sha256": sha256_object(draws),
        "regional_parameter_sha256": regional_parameter_sha256(
            tuple(local.columns[1:]),
            params["ppe"].to_numpy(),
            params["fallspeed"].to_numpy(),
        ),
    }
    with pytest.raises(ValidationError, match="exactly 1000"):
        _invalid_draw_source(
            common | {"values": draws[:-1], "draw_ids": tuple(range(999))}
        )
    source = RegionalCoverDrawSource(**common)
    config = RegionalDrawLoveConfig(
        local_basin_diameter_m=12.9,
        max_ring=3,
        repeats=1000,
        stochastic=False,
        retain_samples=True,
    )
    result = run_love_from_regional_draws(
        local,
        source,
        params,
        rings.iloc[8:11],
        config,
        local_site_id="local-site",
        local_sample_id="local-sample",
    )
    assert result.samples["cover"].shape == (1000, 3, 10)
    assert (
        result.manifest.parameters["regional_draw_source"]["diagnostic_prefix"] is False
    )
    assert "regional_pollen" not in result.manifest.inputs
    bundle = result.write(tmp_path / "draw-only")
    assert (bundle / "run_manifest.json").is_file()
