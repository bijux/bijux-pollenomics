"""Exercise keyed cross-ring moments and the selection decomposition."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.api import LoveConfig, run_love
from bijux_pollenomics_lra.models.configuration import SHARED_LOCAL_DRAW_PROFILE
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.paired_radius import (
    MAX_REPEATS,
    MAX_TAXA,
    RingDraws,
    compare_love_radii,
    compare_paired_rings,
)
from bijux_pollenomics_lra.resources.examples import load_love_example

ROOT = next(
    path for path in Path(__file__).resolve().parents if (path / "configs").is_dir()
)
EXAMPLES = (
    ROOT / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data"
)
PINS = {
    "LOVEexamplePollen.json": "40e94bd1b261097ba6417054975f60a6d525b239cf3604079030e0929f0e0fcc",
    "LOVEexampleParams.json": "34e861280b7a6ee4bc2d938f2f7c891ea057c44cdc3bfd60e5c27eadca915430",
    "LOVEexampleRings.json": "bd574247e704e446dd2d3d70895aeefeae6d6d9f067436e289692cf3a5048445",
}


def _ring(
    name: str,
    ids: tuple[int, ...],
    values: list[list[float]],
    statuses: tuple[str, ...] | None = None,
) -> RingDraws:
    return RingDraws(
        name,
        ids,
        ("A", "B"),
        np.asarray(values, dtype=np.float64),
        statuses or ("valid",) * len(ids),
    )


def _example() -> Any:
    for name, expected in PINS.items():
        if sha256((EXAMPLES / name).read_bytes()).hexdigest() != expected:
            pytest.fail("Bundled LOVE source identity differs", pytrace=False)
    local, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        3,
        repeats=32,
        stochastic=True,
        seed=42,
        ppe_error=True,
        retain_samples=True,
        local_draw_profile=SHARED_LOCAL_DRAW_PROFILE,
        ring_identity_profile="ordered-ring-id-v1",
    )
    result = run_love(
        local,
        regional,
        parameters["ppes"],
        rings.iloc[8:11].copy(),
        config,
        regional_cover_draws=np.full((32, len(local.columns) - 1), 0.1),
    )
    for name, expected in PINS.items():
        if sha256((EXAMPLES / name).read_bytes()).hexdigest() != expected:
            pytest.fail("Bundled LOVE source changed during replay", pytrace=False)
    return result


def test_pairing_changes_contrast_without_changing_marginals() -> None:
    left = _ring("near", (3, 7), [[0.1, 0.9], [0.9, 0.1]])
    aligned = _ring("far", (3, 7), [[0.1, 0.9], [0.9, 0.1]])
    same = compare_paired_rings(left, aligned)
    assert same.common_draw_ids == (3, 7)
    assert same.contrast_covariance is not None
    assert all(value == 0 for row in same.contrast_covariance for value in row)
    # Reordering rows together with their identities leaves the result unchanged.
    reordered = _ring("far", (7, 3), [[0.9, 0.1], [0.1, 0.9]])
    assert compare_paired_rings(left, reordered) == same
    # Reassigning values to fixed identities preserves each marginal but changes the paired law.
    opposite = compare_paired_rings(
        left, _ring("far", (3, 7), [[0.9, 0.1], [0.1, 0.9]])
    )
    assert opposite.contrast_covariance is not None
    assert opposite.contrast_covariance[0][0] > 0
    assert same.joint_covariance is not None and opposite.joint_covariance is not None
    for i in (0, 1, 2, 3):
        assert same.joint_covariance[i][i] == opposite.joint_covariance[i][i]
    assert same.joint_covariance[0][2] == -opposite.joint_covariance[0][2]


def test_exact_paired_variance_depends_on_joint_draw_identity() -> None:
    ids = (0, 1, 2, 3)
    low = [0.25, 0.75]
    high = [0.75, 0.25]
    left = _ring("near", ids, [low, low, high, high])
    joint_designs = (
        ([low, low, high, high], Fraction(1, 12), Fraction(0)),
        ([low, high, low, high], Fraction(0), Fraction(1, 6)),
        ([high, high, low, low], Fraction(-1, 12), Fraction(1, 3)),
    )
    for right_values, cross_covariance, contrast_variance in joint_designs:
        result = compare_paired_rings(left, _ring("far", ids, right_values))
        assert result.joint_covariance is not None
        assert result.contrast_covariance is not None
        joint = result.joint_covariance
        assert joint[0][0] == joint[2][2] == Fraction(1, 12)
        assert joint[0][2] == cross_covariance
        assert result.contrast_covariance[0][0] == contrast_variance
        assert contrast_variance == joint[0][0] + joint[2][2] - 2 * joint[0][2]


def test_selection_effect_is_not_paired_change() -> None:
    near = _ring("near", (10, 20), [[1.0, 0.0], [0.0, 1.0]])
    far = _ring(
        "far",
        (10, 20),
        [[1.0, 0.0], [float("nan"), float("nan")]],
        ("valid", "nonfinite"),
    )
    summary = compare_paired_rings(near, far)
    assert summary.statuses == ((10, "valid", "valid"), (20, "valid", "nonfinite"))
    assert summary.common_draw_ids == (10,)
    assert summary.contrast_covariance is None and summary.joint_covariance is None
    a = summary.shifts[0]
    assert a.left_mean == Fraction(1, 2) and a.right_mean == 1
    assert a.common_shift == 0 and a.left_selection == Fraction(-1, 2)
    assert a.right_selection == 0 and a.total_shift == Fraction(1, 2)
    assert a.total_shift == a.common_shift + a.right_selection - a.left_selection
    full = compare_paired_rings(near, _ring("far", (10, 20), [[1.0, 0.0], [0.0, 1.0]]))
    assert all(s.left_selection == s.right_selection == 0 for s in full.shifts)


def test_equal_seed_does_not_align_different_random_consumption() -> None:
    first = np.random.default_rng(42)
    second = np.random.default_rng(42)
    second.normal()
    original = first.integers(0, 2**31, size=4)
    shifted = second.integers(0, 2**31, size=4)
    assert not np.array_equal(original, shifted)
    repeated = np.random.default_rng(42)
    np.testing.assert_array_equal(original, repeated.integers(0, 2**31, size=4))


def test_success_selection_can_reverse_a_paired_contrast() -> None:
    ids = (0, 1, 2, 3)
    left = _ring("near", ids, [[0.75, 0.25], [0.75, 0.25], [0.25, 0.75], [0.25, 0.75]])
    unresolved = _ring(
        "far",
        ids,
        [
            [0.5, 0.5],
            [0.5, 0.5],
            [float("nan"), float("nan")],
            [float("nan"), float("nan")],
        ],
        ("valid", "valid", "nonfinite", "nonfinite"),
    )
    selected = compare_paired_rings(left, unresolved)
    assert selected.common_draw_ids == (0, 1)
    assert selected.shifts[0].common_shift == Fraction(-1, 4)
    # The known left values and unit-bounded right values yield sharp bounds
    # for hypothetical completions; failed draws are not assigned values.
    observed_sum = Fraction(-1, 2)
    left_unresolved_sum = Fraction(1, 2)
    completion_bounds = (
        (observed_sum - left_unresolved_sum) / 4,
        (observed_sum + 2 - left_unresolved_sum) / 4,
    )
    assert completion_bounds == (Fraction(-1, 4), Fraction(1, 4))
    completed = _ring("far", ids, [[0.5, 0.5], [0.5, 0.5], [0.75, 0.25], [0.75, 0.25]])
    hypothetical = compare_paired_rings(left, completed)
    assert hypothetical.shifts[0].common_shift == Fraction(1, 8)
    assert (
        completion_bounds[0]
        <= hypothetical.shifts[0].common_shift
        <= completion_bounds[1]
    )


def test_missing_ids_and_empty_common_population_are_explicit() -> None:
    left = _ring("left", (1, 2), [[0.2, 0.8], [0.3, 0.7]], ("valid", "nonfinite"))
    right = _ring("right", (2, 3), [[0.4, 0.6], [0.5, 0.5]], ("valid", "valid"))
    result = compare_paired_rings(left, right)
    assert result.common_draw_ids == ()
    assert result.statuses == (
        (1, "valid", "absent"),
        (2, "nonfinite", "valid"),
        (3, "absent", "valid"),
    )
    assert result.joint_covariance is None
    assert all(
        s.total_shift is not None and s.common_shift is None for s in result.shifts
    )


def test_admission_refuses_aliases_axes_and_unsafe_numeric_inputs() -> None:
    left = _ring("left", (1, 2), [[0.2, 0.8], [0.3, 0.7]])
    right = _ring("right", (1, 2), [[0.4, 0.6], [0.5, 0.5]])
    alternatives = (
        replace(right, draw_ids=(1, 1)),
        replace(right, draw_ids=(True, 2)),
        replace(right, taxa=("B", "A")),
        replace(right, statuses=("valid", "mystery")),
        replace(right, statuses=("unsupported", "valid")),
        replace(right, values=np.ma.array(right.values, mask=False)),
        replace(right, values=np.array([[0.4, 0.6], [0.5, np.nan]])),
        replace(right, values=np.array([[0.4, 0.6], [0.5, 1.1]])),
        replace(right, values=np.array([[0, 1], [1, 0]], dtype=int)),
        replace(right, values=np.ones((3, 2))),
        replace(right, ring_id="left"),
        RingDraws(
            "right",
            tuple(range(MAX_REPEATS + 1)),
            ("A",),
            np.ones((MAX_REPEATS + 1, 1)),
            ("valid",) * (MAX_REPEATS + 1),
        ),
        RingDraws(
            "right",
            (1,),
            tuple(f"t{i}" for i in range(MAX_TAXA + 1)),
            np.ones((1, MAX_TAXA + 1)),
            ("valid",),
        ),
    )
    for bad in alternatives:
        with pytest.raises(ValidationError):
            compare_paired_rings(left, bad)


def _witness(values: np.ndarray, taxon: int) -> dict[str, Any]:
    fractions = [[Fraction.from_float(float(value)) for value in row] for row in values]
    scale = max(value.denominator for row in fractions for value in row)
    draws = [[int(value * scale) for value in row] for row in fractions]
    n, width = values.shape
    sums = [sum(row[i] for row in draws) for i in range(width)]
    centered = [[n * row[i] - sums[i] for i in range(width)] for row in draws]
    matrix = [
        [sum(row[i] * row[j] for row in centered) for j in range(width)]
        for i in range(width)
    ]
    den = n * n * (n - 1) * scale * scale
    weights = [{"numerator": 0, "denominator": 1} for _ in range(width)]
    weights[taxon]["numerator"] = -1
    weights[taxon + width // 2]["numerator"] = 1
    numerator = (
        matrix[taxon][taxon]
        + matrix[taxon + width // 2][taxon + width // 2]
        - 2 * matrix[taxon][taxon + width // 2]
    )
    return {
        "draws": draws,
        "width": width,
        "scale": scale,
        "sample": True,
        "matrix": matrix,
        "denominator": den,
        "weighted": {"weights": weights, "numerator": numerator, "denominator": den},
    }


def test_shared_love_repeat_identity_survives_runtime_comparison() -> None:
    result = _example()
    account = compare_love_radii(result, "ring_1", "ring_3")
    assert account.source_identity == result._content_identity
    assert len(account.source_inputs) == 6
    assert account.common_draw_ids == tuple(range(32))
    assert account.joint_covariance is not None
    assert account.contrast_covariance is not None
    for shift in account.shifts:
        assert shift.common_shift is not None
        assert shift.right_selection is not None
        assert shift.left_selection is not None
        assert shift.total_shift == (
            shift.common_shift + shift.right_selection - shift.left_selection
        )


def test_actual_shared_love_result_and_real_gram_checker() -> None:
    configured = os.environ.get("BIJUX_LRA_FINITE_COVARIANCE_CHECKER")
    if not configured:
        pytest.skip("compiled finite covariance checker not supplied")
    result = _example()
    account = compare_love_radii(result, "ring_1", "ring_3")
    assert account.source_identity == result._content_identity
    assert len(account.source_inputs) == 6 and len(account.common_draw_ids) == 32
    assert (
        account.joint_covariance is not None and account.contrast_covariance is not None
    )
    assert account.numerical_covariance_status is not None
    assert all(
        value == "estimated"
        for row in account.numerical_covariance_status
        for value in row
    )
    for shift in account.shifts:
        assert shift.left_mean is not None and shift.right_mean is not None
        assert float(shift.left_mean) == pytest.approx(
            result.cover["mean"].loc["ring_1", shift.taxon], abs=2e-15, rel=0
        )
        assert float(shift.right_mean) == pytest.approx(
            result.cover["mean"].loc["ring_3", shift.taxon], abs=2e-15, rel=0
        )
        assert shift.common_shift is not None
        assert shift.right_selection is not None
        assert shift.left_selection is not None
        assert shift.total_shift == (
            shift.common_shift + shift.right_selection - shift.left_selection
        )
    index = account.taxa.index("Betula")
    n_taxa = len(account.taxa)
    paired = account.contrast_covariance[index][index]
    assert paired > 0
    assert (
        account.joint_covariance[index][index]
        + account.joint_covariance[n_taxa + index][n_taxa + index]
    ) / paired > 100
    cover = result.samples["cover"]
    combined = np.concatenate((cover[:, 0, :], cover[:, 2, :]), axis=1)
    request = _witness(combined, index)
    checker = Path(configured).resolve(strict=True)
    checked = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert checked.returncode == 0 and checked.stdout == b"weighted-accepted\n"
    assert (
        Fraction(request["weighted"]["numerator"], request["weighted"]["denominator"])
        == paired
    )
    request["weighted"]["numerator"] += 1
    assert (
        subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        ).returncode
        != 0
    )
    # An in-place change cannot be presented as the same sealed producer result.
    result.samples["cover"][0, 0, 0] = 0.123
    with pytest.raises(ValidationError, match="changed after production"):
        compare_love_radii(result, "ring_1", "ring_3")
