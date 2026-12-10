"""Check regional corrections on the retained C0023 LOVE consumer case."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any
import warnings

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


def _fraction(value: float) -> Fraction:
    return Fraction.from_float(float(value))


def _requests(
    cover: np.ndarray, local: np.ndarray, regional: np.ndarray, observed: np.ndarray
) -> list[dict[str, Any]]:
    if not (cover.shape == local.shape == regional.shape == observed.shape):
        raise ValueError("correction axes differ")
    local_terms = [
        _fraction(x) * _fraction(y) for x, y in zip(cover, local, strict=True)
    ]
    regional_terms = [
        _fraction(x) * _fraction(y) for x, y in zip(cover, regional, strict=True)
    ]
    if any(value < 0 for value in local_terms + regional_terms):
        raise ValueError("negative correction term")
    denominator = sum(local_terms, Fraction())
    if denominator <= 0:
        raise ValueError("zero correction denominator")
    computed = float(np.sum(cover * local))
    if not np.isfinite(computed) or abs(_fraction(computed) - denominator) > Fraction(
        1, 10**15
    ):
        raise ValueError("denominator residual")
    scale = math.lcm(*(x.denominator for x in local_terms + regional_terms))
    terms = [int(value * scale) for value in local_terms]
    requests = []
    for numerator, actual in zip(regional_terms, observed, strict=True):
        exact = numerator / denominator
        if not np.isfinite(actual) or abs(_fraction(actual) - exact) > Fraction(
            1, 10**12
        ):
            raise ValueError("correction residual")
        requests.append(
            {
                "terms": terms,
                "numerator": int(numerator * scale),
                "denominator": sum(terms),
                "result": exact.numerator,
                "resultDen": exact.denominator,
            }
        )
    return requests


def test_retained_love_regional_corrections(monkeypatch: pytest.MonkeyPatch) -> None:
    regional_draws: list[np.ndarray] = []
    corrections: list[np.ndarray] = []
    outputs: list[np.ndarray] = []
    regional_owner = analytical._prepared_regional_cover
    love_owner = analytical._lov_arrays

    def capture_regional(*args: Any, **kwargs: Any) -> np.ndarray:
        value = regional_owner(*args, **kwargs)
        regional_draws.append(value.copy())
        return value

    def capture_love(*args: Any, **kwargs: Any) -> np.ndarray:
        corrections.append(np.asarray(args[4], dtype=float).copy())
        value = love_owner(*args, **kwargs)
        outputs.append(value.copy())
        return value

    monkeypatch.setattr(analytical, "_prepared_regional_cover", capture_regional)
    monkeypatch.setattr(analytical, "_lov_arrays", capture_love)
    local, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=1,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        result = run_love(local, regional, parameters["ppes"], rings, config)
    assert result.auxiliary["valid_ring"].tolist() == [False] * 7 + [True] * 3
    assert len(regional_draws) == 1 and len(corrections) == 3
    width = len(local.columns) - 1
    regional_k = result.auxiliary["Kreg"]
    local_k = result.auxiliary["Kloc"]
    assert (
        regional_k.columns.tolist()
        == local_k.columns.tolist()
        == local.columns[1:].tolist()
    )
    assert result.cover["mean"].index.equals(regional_k.index)
    trace = Path(
        "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv"
    )
    assert hashlib.sha256(trace.read_bytes()).hexdigest() == (
        "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    )
    with trace.open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["scenario"] == "baseline"]
    assert len(rows) == 100
    assert all(bool(row["mean"]) == (int(row["ring"]) > 7) for row in rows)
    requests = []
    for i in range(3):
        ring_regional = regional_k.iloc[i + 7].to_numpy(dtype=float)
        ring_local = local_k.iloc[i + 7].to_numpy(dtype=float)
        np.testing.assert_array_equal(result.cover["mean"].iloc[i + 7], outputs[i])
        requests.extend(
            _requests(regional_draws[0], ring_local, ring_regional, corrections[i])
        )
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                regional_draws[0], ring_local, ring_regional, np.roll(corrections[i], 1)
            )
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                regional_draws[0], np.roll(ring_local, 1), ring_regional, corrections[i]
            )
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                regional_draws[0], ring_local, np.roll(ring_regional, 1), corrections[i]
            )
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                np.roll(regional_draws[0], 1), ring_local, ring_regional, corrections[i]
            )
        with pytest.raises(ValueError, match="zero correction denominator"):
            _requests(regional_draws[0], np.zeros(width), ring_regional, corrections[i])
    assert len(requests) == 30
    checker = os.environ.get("BIJUX_LRA_REGIONAL_CORRECTION_CHECKER")
    if os.environ.get("BIJUX_LRA_REQUIRE_REGIONAL_CORRECTION") == "1" and not checker:
        pytest.fail("Regional correction checker is required")
    if checker:

        def invoke(request: dict[str, Any]) -> tuple[int, bytes]:
            completed = subprocess.run(
                [str(Path(checker))],
                input=json.dumps(request).encode(),
                capture_output=True,
                timeout=15,
                check=False,
            )
            return completed.returncode, completed.stdout

        for request in requests:
            assert invoke(request) == (0, b"accepted\n")
        first = requests[0]
        for changed in (
            {**first, "denominator": 0},
            {**first, "numerator": first["numerator"] + 1},
            {**first, "terms": first["terms"][1:]},
            {**first, "resultDen": 0},
        ):
            assert invoke(changed) == (1, b"rejected\n")


def test_subnormal_kernel_refuses_underflowed_denominator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.models.errors import ValidationError

    local, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=1, stochastic=False
    )
    monkeypatch.setattr(analytical, "DispersalFactorK", lambda *_args: 5e-324)
    with pytest.raises(
        ValidationError, match="correction denominator is zero or undefined"
    ):
        run_love(local, regional, parameters["ppes"], rings, config)
