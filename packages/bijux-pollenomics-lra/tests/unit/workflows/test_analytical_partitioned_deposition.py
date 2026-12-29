"""Exercise the declared analytical radial partition through LOVE."""

from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LRAConfig,
    RevealsConfig,
    ValidationError,
    run_love,
    run_lra,
)
from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from bijux_pollenomics_lra.reconstruction import analytical

from .test_analytical_deposition_profile import _inputs

PROFILE = "ordered-radial-partition-v1"


@pytest.mark.parametrize(
    "method",
    ["gpm neutral", "gpm unstable", "lsm unstable", "lsm unstable low", "1overd"],
)
def test_real_kernel_partitions_at_the_same_radius(method: str) -> None:
    pollen, params, rings, config = _inputs(40.0)
    rings.loc[0, "inner"] = 10.0
    config = replace(
        config, distance_weighting=method, analytical_deposition_profile=PROFILE
    )
    result = run_love(
        pollen, pollen, params, rings, config, regional_cover_draws=[[0.5, 0.5]]
    )
    local = result.auxiliary["Kloc"].to_numpy()[0]
    regional = result.auxiliary["Kreg"].to_numpy()[0]
    full_argument = 10.0 if method.startswith("gpm") else 20.0
    whole = DispersalFactorK(0.03, "peatland", full_argument, method, 100_000)
    assert np.all(local > 0) and np.all(regional > 0)
    np.testing.assert_allclose(local + regional, whole, rtol=1e-11, atol=1e-14)
    assert result.manifest.parameters["analytical_deposition_profile"] == PROFILE
    assert "ordered-radial-partition" in result.manifest.compatibility_mode


def test_positive_gpm_interval_corrects_the_historical_reversed_boundary() -> None:
    pollen, params, rings, config = _inputs(15.0)
    rings.loc[0, "inner"] = 10.0
    result = run_love(
        pollen,
        pollen,
        params,
        rings,
        replace(config, analytical_deposition_profile=PROFILE),
        regional_cover_draws=[[0.5, 0.5]],
    )
    assert (result.auxiliary["Kloc"].to_numpy() > 0).all()


@pytest.mark.parametrize(
    "kind", ["gap", "overlap", "reversed", "wrong_shore", "past_cutoff"]
)
def test_incompatible_geometry_refused(kind: str) -> None:
    pollen, params, _, config = _inputs()
    rings = pd.DataFrame(
        {"inner": [10.0, 40.0], "outer": [40.0, 100.0], "mean": [25.0, 70.0]}
    )
    if kind == "gap":
        rings.loc[1, "inner"] = 50.0
    elif kind == "overlap":
        rings.loc[1, "inner"] = 39.0
    elif kind == "reversed":
        rings.loc[1, "outer"] = 35.0
    elif kind == "wrong_shore":
        rings.loc[0, "inner"] = 11.0
    else:
        rings.loc[1, "outer"] = 100_001.0
    with pytest.raises(ValidationError):
        run_love(
            pollen,
            pollen,
            params,
            rings,
            replace(config, max_ring=2, analytical_deposition_profile=PROFILE),
            regional_cover_draws=[[0.5, 0.5]],
        )


def test_empty_regional_interval_is_zero_and_admitted() -> None:
    pollen, params, rings, config = _inputs(100_000.0)
    rings.loc[0, "inner"] = 10.0
    result = run_love(
        pollen,
        pollen,
        params,
        rings,
        replace(config, analytical_deposition_profile=PROFILE),
        regional_cover_draws=[[0.5, 0.5]],
    )
    assert (result.auxiliary["Kreg"].to_numpy() == 0).all()


def test_exact_source_boundary_cannot_round_onto_cutoff() -> None:
    pollen, params, rings, config = _inputs(100_000.0)
    rings["inner"] = pd.Series(["10"], dtype=object)
    rings["outer"] = pd.Series(["100000.00000000000000001"], dtype=object)
    with pytest.raises(ValidationError, match="not representable"):
        run_love(
            pollen,
            pollen,
            params,
            rings,
            replace(config, analytical_deposition_profile=PROFILE),
            regional_cover_draws=[[0.5, 0.5]],
        )


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_source_diameter_cannot_round_onto_declared_shore(method: str) -> None:
    _, _, _, config = _inputs()
    kwargs = (
        {"analytical_deposition_profile": PROFILE}
        if method == "analytical"
        else {"method": "optimized", "optimized_profile": PROFILE}
    )
    with pytest.raises(ValidationError, match="exactly representable"):
        replace(
            cast(Any, config),
            local_basin_diameter_m=Decimal("20.00000000000000001"),
            **kwargs,
        )


@pytest.mark.parametrize("invalid", [0.0, -1.0, np.nan, np.inf])
def test_nonempty_partition_refuses_invalid_analytical_factor(
    invalid: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    pollen, params, rings, config = _inputs(40.0)
    rings.loc[0, "inner"] = 10.0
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


def _boke_declared_radius_m() -> float:
    root = Path(__file__).resolve().parents[5]
    source = json.loads(
        (root / "data/neotoma/raw/bokesjon-core-sources/basin-sources.json").read_text()
    )
    radius = source["sources"]["landclim_metadata"]["facts"]["radius_m"]
    assert (
        radius
        == source["sources"]["saved_nominal_request"]["facts"]["diameter_m"] / 2
        == 80
    )
    return float(radius)


@pytest.mark.parametrize(
    ("partitioned", "boundary", "reason"),
    [
        (False, "below", "no_valid_local_rings"),
        (False, "equal", "no_valid_local_rings"),
        (False, "above", None),
        (True, "below", "invalid_input"),
        (True, "equal", None),
        (True, "above", "invalid_input"),
    ],
)
def test_analytical_profiles_keep_distinct_shore_admission(
    partitioned: bool, boundary: str, reason: str | None
) -> None:
    """Use only the retained Bökesjön geometry label with controlled pollen and cover."""
    pollen, params, _, config = _inputs(200.0)
    radius = _boke_declared_radius_m()
    inner = {
        "below": np.nextafter(radius, 0),
        "equal": radius,
        "above": np.nextafter(radius, np.inf),
    }[boundary]
    area = np.pi * (200.0**2 - inner**2)
    rings = pd.DataFrame(
        {
            "inner": [inner],
            "outer": [200.0],
            "mean": [(inner + 200.0) / 2],
            "ring": [area],
            "terrestrial": [area],
        }
    )
    config = replace(config, local_basin_diameter_m=2 * radius)
    if partitioned:
        config = replace(config, analytical_deposition_profile=PROFILE)
    if reason is not None:
        message = (
            "start at the declared basin shore"
            if partitioned
            else "No requested local ring is supported"
        )
        with pytest.raises(ValidationError, match=message) as error:
            run_love(
                pollen, pollen, params, rings, config, regional_cover_draws=[[0.5, 0.5]]
            )
        assert error.value.reason_code == reason
        return
    result = run_love(
        pollen, pollen, params, rings, config, regional_cover_draws=[[0.5, 0.5]]
    )
    assert result.auxiliary["valid_ring"].tolist() == [True]
    # These are analytical profiles. Zero terrestrial area is an input
    # disposition, not a measured zero cover or a replacement for the shore gate.
    zero_land = run_love(
        pollen,
        pollen,
        params,
        rings.assign(terrestrial=0.0),
        config,
        regional_cover_draws=[[0.5, 0.5]],
    )
    pd.testing.assert_frame_equal(zero_land.cover["mean"], result.cover["mean"])
    pd.testing.assert_frame_equal(
        zero_land.auxiliary["raw_mean_cell_status"],
        result.auxiliary["raw_mean_cell_status"],
    )


def test_boke_declared_basin_propagates_realized_support_through_paired_workflow() -> (
    None
):
    """Only the radius comes from BOKE; pollen, parameters and outer ring are controls."""
    radius = _boke_declared_radius_m()
    pollen, params, rings, config = _inputs(200.0)
    rings.loc[0, "inner"] = radius
    rings.loc[0, "mean"] = (radius + 200) / 2
    love = replace(
        config, local_basin_diameter_m=2 * radius, analytical_deposition_profile=PROFILE
    )
    paired = LRAConfig(
        RevealsConfig(
            "lake",
            300,
            distance_weighting="gpm neutral",
            iterations=1,
            stochastic=False,
        ),
        love,
    )
    result = run_lra(pollen, pollen, params, rings, paired, input_ownership="snapshot")
    extent = result.manifest.parameters["effective_regional_extent"][
        "love_deposition_support"
    ]
    assert extent["kind"] == "ordered-radial-partition"
    assert extent["per_output_partitions"] == [
        {
            "output_ring_index": 1,
            "local_interval_m": [80.0, 200.0],
            "regional_interval_m": [200.0, 100_000.0],
        }
    ]
    assert result.local.manifest.parameters["source_geometry"] == PROFILE


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_retained_boke_geometry_refuses_uncovered_shore(method: str) -> None:
    """Test the retained report's declared geometry; its request bytes are external."""
    root = Path(__file__).resolve().parents[5]
    report = json.loads(
        (
            root
            / "reports/science/pollen-reconstruction/bokesjon-pilot/parameter-sensitivity/result/report.json"
        ).read_text()
    )
    assert (
        report["source_request_sha256"]
        == "8b91a11f52b0ea27ecb0f2868d2d46cb6c5735860783e8aef805be1cac1aa050"
    )
    support = report["support"]
    local = next(record for record in support["records"] if record["role"] == "local")
    diameter = local["basin_assumption"]["diameter_m"]
    rings = pd.DataFrame(
        [
            {
                "inner": ring["inner_m"],
                "outer": ring["outer_m"],
                "mean": ring["mean_m"],
                "ring": ring["ring_area_m2"],
                "terrestrial": ring["terrestrial_area_m2"],
            }
            for ring in support["rings"]
        ]
    )
    assert diameter / 2 == 80 and rings.iloc[0]["inner"] == 81
    pollen, params, _, config = _inputs()
    if method == "analytical":
        config = replace(
            config,
            local_basin_diameter_m=diameter,
            max_ring=2,
            analytical_deposition_profile=PROFILE,
        )
    else:
        config = replace(
            config,
            method="optimized",
            local_basin_diameter_m=diameter,
            max_ring=1,
            optimized_profile=PROFILE,
        )
    with pytest.raises(ValidationError, match="start at the declared basin shore"):
        run_love(
            pollen, pollen, params, rings, config, regional_cover_draws=[[0.5, 0.5]]
        )
