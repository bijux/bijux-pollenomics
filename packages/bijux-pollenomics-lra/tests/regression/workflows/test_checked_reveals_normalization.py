"""Compare exact two-taxon normalization with the REVEALS numerical owner."""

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

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction import regional

_TOLERANCE_PERCENT = 1e-12


def _request(executable: Path, payload: object) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(executable)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )


def _reference(
    pollen: np.ndarray, ppe: np.ndarray, deposition: np.ndarray
) -> tuple[list[int], list[Fraction]]:
    """Use the exact rationals represented by the actual binary64 inputs."""
    weights = [
        Fraction.from_float(float(p))
        / (Fraction.from_float(float(a)) * Fraction.from_float(float(d)))
        for p, a, d in zip(pollen, ppe, deposition, strict=True)
    ]
    denominator = math.lcm(*(value.denominator for value in weights))
    numerators = [
        value.numerator * (denominator // value.denominator) for value in weights
    ]
    total = sum(numerators)
    return numerators, [Fraction(100 * value, total) for value in numerators]


def test_reveals_rejects_invalid_normalization_inputs() -> None:
    for pollen, ppe, deposition in (
        ([0, 0], [2, 1], [1, 1]),
        ([9, 1], [0, 1], [1, 1]),
        ([9, 1], [2, 1], [float("inf"), 1]),
    ):
        with pytest.raises(ValidationError):
            regional.reveals_cover(pollen, ppe, deposition, round_digits=None)


def test_exact_normalization_shadows_real_reveals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_NORMALIZATION_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected)
    owner = regional._reveals_percentages
    checked: list[tuple[list[int], list[float]]] = []
    supplied = [
        ([9, 1], [2, 1], [1, 1]),
        ([27, 3], [2, 1], [1, 1]),
        ([1, 9], [1, 2], [1, 1]),
        ([0, 1], [2, 1], [1, 1]),
        ([1e308, 1e308], [1, 1], [1, 1]),
    ]

    def compare(pollen: np.ndarray, ppe: np.ndarray, deposition: np.ndarray) -> Any:
        assert pollen.shape == ppe.shape == (1, 2) and deposition.shape == (2,)
        expected_pollen, expected_ppe, expected_deposition = supplied[len(checked)]
        np.testing.assert_array_equal(pollen[0], expected_pollen)
        np.testing.assert_array_equal(ppe[0], expected_ppe)
        np.testing.assert_array_equal(deposition, expected_deposition)
        numerators, expected = _reference(pollen[0], ppe[0], deposition)
        request = {
            "first": numerators[0],
            "second": numerators[1],
            "total": sum(numerators),
            "scale": 7,
        }
        response = _request(executable, request)
        assert response.returncode == 0 and response.stdout == b"accepted\n"
        actual = owner(pollen, ppe, deposition)
        assert all(
            math.isclose(
                float(value), float(target), rel_tol=0, abs_tol=_TOLERANCE_PERCENT
            )
            for value, target in zip(actual[0], expected, strict=True)
        )
        checked.append((numerators, actual[0].tolist()))
        return actual

    monkeypatch.setattr(regional, "_reveals_percentages", compare)
    base = regional.reveals_cover([9, 1], [2, 1], [1, 1], round_digits=None)
    scaled = regional.reveals_cover([27, 3], [2, 1], [1, 1], round_digits=None)
    swapped = regional.reveals_cover([1, 9], [1, 2], [1, 1], round_digits=None)
    zero = regional.reveals_cover([0, 1], [2, 1], [1, 1], round_digits=None)
    extreme = regional.reveals_cover([1e308, 1e308], [1, 1], [1, 1], round_digits=None)
    assert len(checked) == 5
    np.testing.assert_allclose(extreme, [50, 50], rtol=0, atol=_TOLERANCE_PERCENT)
    np.testing.assert_allclose(base, scaled, rtol=0, atol=_TOLERANCE_PERCENT)
    np.testing.assert_allclose(base, swapped[::-1], rtol=0, atol=_TOLERANCE_PERCENT)
    np.testing.assert_allclose(zero, [0, 100], rtol=0, atol=_TOLERANCE_PERCENT)
    _, wrong = _reference(np.array([9.0, 1.0]), np.array([1.0, 2.0]), np.ones(2))
    assert abs(float(wrong[0]) - base[0]) > _TOLERANCE_PERCENT

    first, second = checked[0][0]
    valid = {"first": first, "second": second, "total": first + second, "scale": 7}
    for invalid in (
        {**valid, "total": first + second + 1},
        {**valid, "scale": 0},
        {**valid, "first": -1},
        {**valid, "first": True},
        {"first": 0, "second": 0, "total": 0, "scale": 1},
        {"first": first, "second": second, "total": first + second},
    ):
        response = _request(executable, invalid)
        assert response.returncode != 0 and response.stdout == b"rejected\n"
