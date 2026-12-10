"""Check retained LOVE covariance against an exact finite Gram witness."""

from __future__ import annotations

from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any, TypedDict

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction.composition import conditioned_draw_covariance
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local


class CovarianceRequest(TypedDict):
    draws: list[list[int]]
    weights: list[int]
    matrix: list[list[int]]


def _check(executable: Path, request: object) -> bool:
    response = subprocess.run(
        [str(executable)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if (response.returncode, response.stdout) not in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
    ):
        pytest.fail("Covariance checker returned an invalid response")
    return response.returncode == 0


def _request(draws: np.ndarray, weights: list[int]) -> tuple[CovarianceRequest, int]:
    exact = [[Fraction.from_float(float(v)) for v in row] for row in draws]
    scale = math.lcm(*(v.denominator for row in exact for v in row))
    rows = [[v.numerator * (scale // v.denominator) for v in row] for row in exact]
    width = len(weights)
    matrix = [
        [
            sum(
                (rows[a][i] - rows[b][i]) * (rows[a][j] - rows[b][j])
                for a, b in ((0, 1), (0, 2), (1, 2))
            )
            for j in range(width)
        ]
        for i in range(width)
    ]
    return {"draws": rows, "weights": weights, "matrix": matrix}, scale


def test_actual_love_covariance_has_exact_three_draw_gram_witness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_COVARIANCE_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected)
    original = conditioned_draw_covariance
    checked = []

    def observe(cover: np.ndarray, status: np.ndarray, taxa: list[str]) -> Any:
        result = original(cover, status, taxa)
        for ring in range(cover.shape[1]):
            draws = cover[status[:, ring] == "valid", ring, :]
            if len(draws) != 3:
                continue
            weights = list(range(-5, 5))
            request, scale = _request(draws, weights)
            if not _check(executable, request):
                pytest.fail("Exact Gram checker rejected the actual retained draws")
            matrix = request["matrix"]
            for i, name_i in enumerate(taxa):
                for j, name_j in enumerate(taxa):
                    cell = result[
                        (result.ring == f"ring_{ring + 1}")
                        & (result.taxon_i == name_i)
                        & (result.taxon_j == name_j)
                    ].iloc[0]
                    assert cell.covariance_status == "estimated"
                    assert cell.covariance == float(
                        Fraction(matrix[i][j], 6 * scale * scale)
                    )
            assert (
                sum(
                    weights[i] * weights[j] * matrix[i][j]
                    for i in range(len(weights))
                    for j in range(len(weights))
                )
                > 0
            )
            assert _check(executable, {**request, "weights": [0] * len(weights)})
            assert _check(executable, {**request, "weights": weights[::-1]})
            altered_rows = [row[:] for row in request["draws"]]
            altered_rows[0][0], altered_rows[0][1] = (
                altered_rows[0][1],
                altered_rows[0][0],
            )
            assert not _check(executable, {**request, "draws": altered_rows})
            assert not _check(executable, {**request, "draws": request["draws"][:2]})
            assert not _check(executable, {**request, "weights": weights[:-1]})
            changed: CovarianceRequest = {
                **request,
                "matrix": [row[:] for row in matrix],
            }
            changed["matrix"][0][0] += 1
            assert not _check(executable, changed)
            checked.append(ring)
        return result

    monkeypatch.setattr(local, "conditioned_draw_covariance", observe)
    pollen, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=3,
        stochastic=True,
        seed=17,
        retain_samples=True,
    )
    result = local.run_love(pollen, regional, parameters["ppes"], rings, config)
    assert checked == [7, 8, 9]
    assert "cover_draw_covariance" in result.auxiliary
