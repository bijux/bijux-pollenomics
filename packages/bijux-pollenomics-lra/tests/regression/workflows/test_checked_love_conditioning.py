"""Check signed LOVE conditioning against exact dyadic source draws."""

from __future__ import annotations

from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction.composition import (
    LoveCoverDrawError,
    condition_love_cover,
)
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local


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
        pytest.fail("Conditioning checker returned an invalid response")
    return response.returncode == 0


def _exact(values: np.ndarray) -> tuple[dict[str, object], list[Fraction]]:
    """Represent each finite binary64 input in one exact integer scale."""
    fractions = [Fraction.from_float(float(value)) for value in values]
    denominator = math.lcm(*(value.denominator for value in fractions))
    raw = [value.numerator * (denominator // value.denominator) for value in fractions]
    clipped = [max(value, 0) for value in raw]
    total = sum(clipped)
    if total <= 0:
        raise ValueError("No positive conditioned mass")
    return {"raw": raw, "clipped": clipped, "total": total}, [
        Fraction(value, total) for value in clipped
    ]


def test_actual_love_retains_raw_draws_and_checks_conditioned_axis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_CONDITIONING_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected)
    captures: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []

    def observe(samples: np.ndarray, valid_rings: np.ndarray) -> Any:
        before = samples.copy()
        conditioned, status = condition_love_cover(samples, valid_rings)
        if not np.array_equal(samples, before, equal_nan=True):
            pytest.fail("LOVE conditioning changed raw signed draws")
        for draw, ring in np.argwhere(status == "valid"):
            request, expected = _exact(samples[draw, ring])
            if not _check(executable, request):
                pytest.fail("Exact conditioning checker rejected a source draw")
            actual = conditioned[draw, ring]
            if len(actual) != len(expected) or any(
                not np.isfinite(value)
                or abs(Fraction.from_float(float(value)) - exact) > Fraction(1, 10**12)
                for value, exact in zip(actual, expected, strict=True)
            ):
                pytest.fail("Conditioned taxon axis differs from exact closure")
        repeated, repeated_status = condition_love_cover(conditioned, valid_rings)
        if not np.array_equal(status, repeated_status) or not np.allclose(
            conditioned, repeated, rtol=0, atol=1e-12, equal_nan=True
        ):
            pytest.fail("Repeated numerical conditioning changed the valid result")
        captures.append((before, conditioned.copy(), status.copy()))
        return conditioned, status

    monkeypatch.setattr(local, "condition_love_cover", observe)
    pollen, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=4,
        stochastic=True,
        seed=17,
        retain_samples=True,
    )
    result = local.run_love(pollen, regional, parameters["ppes"], rings, config)
    assert len(captures) == 1
    raw, conditioned, status = captures[0]
    np.testing.assert_array_equal(result.samples["raw_cover"], raw)
    np.testing.assert_array_equal(result.samples["cover"], conditioned)
    assert np.any(raw[np.isfinite(raw)] < 0)
    assert np.any(status == "valid")

    request, _ = _exact(np.array([-1.0, 2.0]))
    invalid = [
        {**request, "clipped": [1, 2], "total": 3},
        {**request, "clipped": [2, 0]},
        {**request, "total": 0},
        {"raw": [-1, 0], "clipped": [0, 0], "total": 0},
    ]
    for item in invalid:
        if _check(executable, item):
            pytest.fail("Conditioning checker accepted a changed or zero-mass vector")


def test_conditioning_precedes_averaging_and_refuses_zero_mass() -> None:
    raw = np.array([[[-1.0, 2.0]], [[2.0, 2.0]]])
    snapshot = raw.copy()
    closed, status = condition_love_cover(raw, np.array([True]))
    np.testing.assert_array_equal(raw, snapshot)
    assert status.tolist() == [["valid"], ["valid"]]
    np.testing.assert_allclose(closed[:, 0].mean(axis=0), [0.25, 0.75])
    after_mean, _ = condition_love_cover(
        raw.mean(axis=0, keepdims=True), np.array([True])
    )
    np.testing.assert_allclose(after_mean[0, 0], [0.2, 0.8])
    with pytest.raises(LoveCoverDrawError) as failure:
        condition_love_cover(np.array([[[-1.0, 0.0]]]), np.array([True]))
    assert failure.value.reason_code == "no_valid_love_cover_draws"
