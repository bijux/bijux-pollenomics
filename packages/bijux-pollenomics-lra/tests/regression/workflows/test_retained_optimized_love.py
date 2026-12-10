"""Compare actual fixed-candidate LOVE optimization with retained R outputs."""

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

import numpy as np
import pytest

from bijux_pollenomics_lra.optimization.solver import ReplayOptimizer, optimize_box
from bijux_pollenomics_lra.reconstruction import optimized
from bijux_pollenomics_lra.resources.examples import load_love_example

_ARCHIVE = Path("packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz")
_REFERENCE = Path(
    "data/method-certification/source-locked-linux-r/reference-bundle/oracle"
)
_PINS = {
    _ARCHIVE: "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c",
    _REFERENCE
    / "C0022.csv": "56971cc1a8cdfc2c45d1941fcf1bb6b5d80b41d0061643eca7b75970e6dfbf6f",
    _REFERENCE
    / "C0024.csv": "5088190e1ad924945bb1fbb26aec2699cf835856cba1895652d795c9250b6447",
}


def _retained(name: str) -> np.ndarray:
    path = _REFERENCE / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == _PINS[path]
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert all(row["kind"] == "numeric" for row in rows)
    return np.asarray([float(row["value"]) for row in rows])


def _flatten(value: Any) -> np.ndarray:
    if isinstance(value, dict):
        return np.concatenate([_flatten(item) for item in value.values()])
    return np.asarray(value).ravel(order="F")


def _check(executable: Path, request: object) -> bool:
    result = subprocess.run(
        [str(executable)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if (result.returncode, result.stdout) not in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
    ):
        pytest.fail("Conditioning checker returned an invalid response")
    return result.returncode == 0


def test_retained_r_fixed_candidates_match_actual_optimizer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for path, expected_digest in _PINS.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected_digest
    local, regional, parameters, rings = load_love_example()
    parameters = dict(parameters)
    parameters["error"] = False
    candidates = np.array([np.full(10, 0.5), np.linspace(0.1, 0.9, 10)])
    captured: list[np.ndarray] = []
    owner = optimize_box

    def observe(*args: Any, **kwargs: Any) -> Any:
        result = owner(*args, **kwargs)
        captured.append(result.x.copy())
        return result

    monkeypatch.setattr(optimized, "optimize_box", observe)
    with pytest.warns(UserWarning, match="Terrestrial area"):
        result = optimized.LOVEoptim(
            local,
            regional,
            parameters,
            rings,
            10,
            repeats=2,
            stochastic=False,
            return_samples=True,
            optimizer=ReplayOptimizer(candidates),
        )
    actual = _flatten(
        {
            "cover": result["cover"],
            "pollenpercentages": result["pollenpercentages"],
            "mBestValue": result["mBestValue"],
        }
    )
    expected = _retained("C0024.csv")
    assert actual.shape == expected.shape == (620,)
    np.testing.assert_array_equal(np.isnan(actual), np.isnan(expected))
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=3e-8, equal_nan=True)
    np.testing.assert_array_equal(
        result["mBestValue"].notna().sum(axis=1), [0] * 6 + [2] * 4
    )
    assert len(captured) == 8
    checker = os.environ.get("BIJUX_LRA_CONDITIONING_CHECKER")
    if os.environ.get("GITHUB_ACTIONS") == "true" and not checker:
        pytest.fail("Hosted candidate closure requires the compiled checker")
    samples = result["cover_samples"]
    for index, candidate in enumerate(captured):
        assert any(np.array_equal(candidate, original) for original in candidates)
        exact = [Fraction.from_float(float(x)) for x in candidate]
        denominator = math.lcm(*(x.denominator for x in exact))
        numerators = [x.numerator * (denominator // x.denominator) for x in exact]
        total = sum(numerators)
        assert total > 0
        if checker is not None:
            request = {"raw": numerators, "clipped": numerators, "total": total}
            assert _check(Path(checker), request)
            assert not _check(Path(checker), {**request, "total": total + 1})
        repeat, ring = divmod(index, 4)
        for value, numerator in zip(samples[repeat, ring + 6], numerators, strict=True):
            assert abs(
                Fraction.from_float(float(value)) - Fraction(numerator, total)
            ) <= Fraction(1, 20000) + Fraction(1, 10**14)

    changed_rings = rings.copy()
    changed_rings.loc[changed_rings.index[6], "terrestrial"] = 0
    with pytest.warns(UserWarning, match="Terrestrial area"):
        changed = optimized.LOVEoptim(
            local,
            regional,
            parameters,
            changed_rings,
            10,
            repeats=2,
            stochastic=False,
            optimizer=ReplayOptimizer(candidates),
        )
    np.testing.assert_array_equal(
        changed["mBestValue"].notna().sum(axis=1), [0] * 7 + [2] * 3
    )


def test_retained_r_objective_refuses_axis_changes() -> None:
    candidate = np.linspace(0.1, 0.9, 10)
    region = np.linspace(0.02, 0.11, 10)
    kernel = np.vstack([np.linspace(0.1, 0.3, 10), np.linspace(0.2, 0.4, 10)])
    fraction = np.array([0.5, 1.0])
    observed = np.linspace(0.03, 0.12, 10)
    ppe = np.linspace(0.5, 2.0, 10)
    reference = _retained("C0022.csv")
    assert reference.shape == (1,)
    assert optimized.tf(
        candidate, region, kernel, fraction, observed, ppe
    ) == pytest.approx(reference[0], abs=3e-10)
    assert (
        abs(
            optimized.tf(candidate[::-1], region, kernel, fraction, observed, ppe)
            - reference[0]
        )
        > 1e-4
    )
    assert not np.isfinite(
        optimized.tf(np.zeros(10), region, kernel, fraction, observed, ppe)
    )
