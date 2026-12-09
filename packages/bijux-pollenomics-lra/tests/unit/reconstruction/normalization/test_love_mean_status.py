"""Preserve the first known analytical status of signed LOVE means."""

import csv
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.analytical import analytical_mean_status
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


def test_mean_status_keeps_mask_negative_and_unknown_distinct() -> None:
    """A missing admitted mean is not a basin mask or a finite zero."""
    mean = pd.DataFrame(
        [[float("nan"), float("nan"), float("nan")], [-0.5, float("nan"), 0.0]]
    )
    valid = pd.Series([False, True])
    status = analytical_mean_status(mean, valid)
    assert status.to_numpy().tolist() == [
        ["basin_mask", "basin_mask", "basin_mask"],
        ["finite_negative", "nonfinite_unknown", "finite_nonnegative"],
    ]
    mean.iloc[0, 0] = 0.0
    with pytest.raises(ValidationError, match="masked"):
        analytical_mean_status(mean, valid)


def test_mean_status_rejects_different_ring_axes() -> None:
    """Misaligned ring labels cannot be assigned to another mean row."""
    mean = pd.DataFrame([[0.1], [0.2]], index=[1.0, 2.0])
    valid = pd.Series([True, False], index=[2.0, 1.0])
    with pytest.raises(ValidationError, match="ring"):
        analytical_mean_status(mean, valid)


def test_actual_love_status_matches_pinned_source_and_serializes(
    tmp_path: Path,
) -> None:
    """The instrumented original example has the same ordered mean-cell statuses."""
    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        source = run_love(local, regional, params["ppes"], rings, config)
        conditioned = run_love(
            local,
            regional,
            params["ppes"],
            rings,
            replace(config, analytical_cover_policy="clip-and-renormalize"),
        )
    status = source.auxiliary["raw_mean_cell_status"]
    pd.testing.assert_frame_equal(status, conditioned.auxiliary["raw_mean_cell_status"])
    assert status.shape == (10, 10)
    values = status.to_numpy().ravel().tolist()
    assert {name: values.count(name) for name in set(values)} == {
        "basin_mask": 70,
        "finite_negative": 16,
        "finite_nonnegative": 14,
    }
    trace = (
        Path(__file__).resolve().parents[6]
        / "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv"
    )
    assert (
        hashlib.sha256(trace.read_bytes()).hexdigest()
        == "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    )
    rows = [
        row
        for row in csv.DictReader(trace.open(encoding="utf-8"))
        if row["scenario"] == "baseline"
    ]
    for row in rows:
        ring = int(row["ring"]) - 1
        expected = (
            "basin_mask"
            if float(row["inner"]) <= float(row["basin_diameter"]) / 2
            else "nonfinite_unknown"
            if not row["mean"] or not np.isfinite(float(row["mean"]))
            else "finite_negative"
            if float(row["mean"]) < 0
            else "finite_nonnegative"
        )
        assert status.iloc[ring][row["taxon"]] == expected
    destination = source.write(tmp_path / "raw")
    status_file = destination / "aux_raw_mean_cell_status.csv"
    assert status_file.is_file()
    observed = pd.read_csv(status_file, index_col=0)
    pd.testing.assert_frame_equal(observed, status, check_names=False)
    checksums = json.loads((destination / "checksums.json").read_text())
    assert (
        checksums[status_file.name]["sha256"]
        == hashlib.sha256(status_file.read_bytes()).hexdigest()
    )
    contract = json.loads((destination / "result_contract.json").read_text())
    assert contract["raw_mean_cell_status_artifact"] == "aux_raw_mean_cell_status.csv"


def test_actual_mean_status_keeps_equal_inner_radius_masked() -> None:
    """A ring beginning exactly at the basin radius is not admitted."""
    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        15.0,
        10,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        result = run_love(local, regional, params["ppes"], rings, config)
    status = result.auxiliary["raw_mean_cell_status"]
    assert float(rings["inner"].iloc[7]) == config.local_basin_diameter_m / 2
    assert (status.iloc[7] == "basin_mask").all()
    assert (status.iloc[8] != "basin_mask").all()


def test_zero_local_pollen_refuses_in_the_actual_consumer() -> None:
    """No pollen is an input refusal, not a basin-masked reconstruction."""
    local, regional, params, rings = load_love_example()
    local.iloc[:, 1:] = 0
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with pytest.raises(ValidationError, match="zero total pollen"):
        run_love(local, regional, params["ppes"], rings, config)


def test_zero_one_taxon_does_not_become_a_basin_mask() -> None:
    """A source zero may still yield a finite signed analytical estimate."""
    local, regional, params, rings = load_love_example()
    local.loc[:, "Alnus"] = 0
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        result = run_love(local, regional, params["ppes"], rings, config)
    status = result.auxiliary["raw_mean_cell_status"]["Alnus"]
    assert (status == "basin_mask").sum() == 7
    assert (status == "finite_negative").sum() == 3
