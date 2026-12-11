"""Connect finite exact diagonal witnesses to retained conditioned LOVE draws."""

from __future__ import annotations

from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import LoveConfig, run_love
from bijux_pollenomics_lra.reconstruction.composition import conditioned_draw_covariance
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local


def _request(values: np.ndarray) -> tuple[dict[str, object], Fraction]:
    exact = [Fraction.from_float(float(value)) for value in values]
    scale = math.lcm(*(value.denominator for value in exact))
    integers = [value.numerator * (scale // value.denominator) for value in exact]
    n = len(integers)
    total = sum(integers)
    numerator = sum((n * value - total) ** 2 for value in integers)
    denominator = n * n * (n - 1) * scale * scale
    return {
        "values": integers,
        "scale": scale,
        "numerator": numerator,
        "denominator": denominator,
    }, Fraction(numerator, denominator)


def _check(executable: Path, requests: list[dict[str, object]]) -> list[bool]:
    response = subprocess.run(
        [str(executable)],
        input=json.dumps(requests).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if response.returncode != 0:
        pytest.fail("Finite diagonal checker failed")
    values = json.loads(response.stdout)
    if (
        not isinstance(values, list)
        or len(values) != len(requests)
        or any(type(value) is not bool for value in values)
    ):
        pytest.fail("Finite diagonal checker returned invalid responses")
    return values


def test_actual_love_finite_diagonal_witness(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    selected = os.environ.get("BIJUX_LRA_FINITE_DIAGONAL_CHECKER")
    if selected is None:
        pytest.skip("Compiled finite diagonal checker was not selected")
    executable = Path(selected)
    captured: dict[str, Any] = {}

    def observe(cover: np.ndarray, status: np.ndarray, taxa: list[str]) -> pd.DataFrame:
        captured.update(cover=cover.copy(), status=status.copy(), taxa=taxa.copy())
        return conditioned_draw_covariance(cover, status, taxa)

    monkeypatch.setattr(local, "conditioned_draw_covariance", observe)
    _, _, _, rings = load_love_example()
    taxa = [f"taxon_{i}" for i in range(31)]
    pollen = pd.DataFrame([[1, *range(10, 41)]], columns=["coordinate", *taxa])
    regional = pd.DataFrame([[1, *range(5, 36)]], columns=["coordinate", *taxa])
    parameters = pd.DataFrame(
        {
            "Taxon": taxa,
            "fallspeed": np.linspace(0.02, 0.06, 31),
            "ppe": np.linspace(1, 3, 31),
            "ppe.error": np.linspace(0.1, 0.3, 31),
        }
    )
    result = run_love(
        pollen,
        regional,
        parameters,
        rings,
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            17,
            repeats=1000,
            stochastic=True,
            seed=42,
            retain_samples=True,
            ring_identity_profile="ordered-ring-id-v1",
        ),
    )
    assert captured["taxa"] == taxa
    cover = captured["cover"]
    statuses = captured["status"]
    np.testing.assert_array_equal(cover, result.samples["cover"])
    np.testing.assert_array_equal(
        statuses, result.auxiliary["cover_draw_status"].to_numpy()
    )
    covariance = result.auxiliary["cover_draw_covariance"]
    saved = result.write(tmp_path / "love")
    persisted = pd.read_csv(
        saved / "aux_cover_draw_covariance.csv",
        index_col=0,
        float_precision="round_trip",
    )
    requests: list[dict[str, object]] = []
    for axis in (0, 15, 30):
        ring = 7
        valid = statuses[:, ring] == "valid"
        assert int(valid.sum()) == 1000
        selected_draws = cover[valid, ring, axis]
        request, exact = _request(selected_draws)
        row = covariance[
            (covariance.ring == "ring_8")
            & (covariance.taxon_i == taxa[axis])
            & (covariance.taxon_j == taxa[axis])
        ].iloc[0]
        saved_row = persisted[
            (persisted.ring == "ring_8")
            & (persisted.taxon_i == taxa[axis])
            & (persisted.taxon_j == taxa[axis])
        ].iloc[0]
        assert row.covariance_status == saved_row.covariance_status == "estimated"
        assert row.valid_draws == saved_row.valid_draws == len(selected_draws)
        assert row.covariance == saved_row.covariance == float(exact)
        assert exact >= 0
        requests.append(request)
    if _check(executable, requests) != [True] * len(requests):
        pytest.fail("Finite checker rejected an actual LOVE diagonal")
    bad = dict(requests[0])
    old_denominator = bad["denominator"]
    assert isinstance(old_denominator, int)
    bad["denominator"] = old_denominator - 1
    one = {"values": [1], "scale": 1, "numerator": 0, "denominator": 1}
    constant = {"values": [3, 3, 3], "scale": 1, "numerator": 0, "denominator": 18}
    if _check(executable, [bad, one, constant]) != [False, False, True]:
        pytest.fail("Finite diagonal invalid and constant controls differ")


def test_filtered_population_and_sample_count_witness() -> None:
    selected = os.environ.get("BIJUX_LRA_FINITE_DIAGONAL_CHECKER")
    if selected is None:
        pytest.skip("Compiled finite diagonal checker was not selected")
    executable = Path(selected)
    cover = np.array([[[0.25]], [[0.5]], [[0.75]], [[1.0]], [[0.0]]])
    statuses = np.array(
        [["valid"], ["zero_positive_mass"], ["valid"], ["valid"], ["nonfinite"]]
    )
    output = conditioned_draw_covariance(cover, statuses, ["a"])
    selected_draws = cover[statuses[:, 0] == "valid", 0, 0]
    request, exact = _request(selected_draws)
    independent = [Fraction.from_float(float(value)) for value in selected_draws]
    mean = sum(independent) / len(independent)
    assert exact == sum((value - mean) ** 2 for value in independent) / (
        len(independent) - 1
    )
    assert output.iloc[0].valid_draws == 3
    assert output.iloc[0].covariance == float(exact)
    altered = dict(request)
    changed_values = cast(list[int], request["values"]).copy()
    changed_values[0] += 1
    altered["values"] = changed_values
    if _check(executable, [request, altered]) != [True, False]:
        pytest.fail("Filtered or changed-draw witness differs")
    only_one = conditioned_draw_covariance(cover[:1], statuses[:1], ["a"])
    assert only_one.iloc[0].covariance_status != "estimated"
