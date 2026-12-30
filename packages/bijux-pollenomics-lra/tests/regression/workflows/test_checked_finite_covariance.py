"""Bind a finite Gram certificate to represented conditioned LOVE draws."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.composition import (
    condition_love_cover,
    conditioned_draw_covariance,
)


def request(values: np.ndarray, *, sample: bool) -> dict[str, Any]:
    """Encode represented finite values at a common exact power-of-two scale."""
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
    return {
        "draws": draws,
        "width": width,
        "scale": scale,
        "sample": sample,
        "matrix": matrix,
        "denominator": n * n * (n - 1 if sample else n) * scale * scale,
    }


def checked(executable: Path, payload: dict[str, Any]) -> bool:
    result = subprocess.run(
        [str(executable)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    accepted = b"weighted-accepted\n" if "weighted" in payload else b"accepted\n"
    assert (result.returncode, result.stdout) in (
        (0, accepted),
        (1, b"rejected\n"),
    )
    return result.returncode == 0


def test_actual_conditioned_finite_covariance_witness() -> None:
    configured = os.environ.get("BIJUX_LRA_FINITE_COVARIANCE_CHECKER")
    if configured is None:
        pytest.skip("compiled finite covariance checker not supplied")
    executable = Path(configured)
    raw = np.array(
        [
            [[1.0, 1.0, 2.0]],
            [[3.0, 1.0, 0.0]],
            [[0.0, 0.0, 0.0]],
            [[1.0, 3.0, 4.0]],
            [[2.0, 1.0, 1.0]],
        ]
    )
    cover, status = condition_love_cover(raw, np.array([True]))
    assert status[:, 0].tolist() == [
        "valid",
        "valid",
        "zero_positive_mass",
        "valid",
        "valid",
    ]
    selected = cover[status[:, 0] == "valid", 0, :]
    for count in (2, 3, 4):
        values = selected[:count]
        sample = request(values, sample=True)
        population = request(values, sample=False)
        assert checked(executable, sample)
        assert checked(executable, population)
        assert sample["matrix"] == population["matrix"]
        assert population["denominator"] * (count - 1) == sample["denominator"] * count
        observed = conditioned_draw_covariance(
            values[:, None, :], np.full((count, 1), "valid"), ["a", "b", "c"]
        )
        assert (observed.covariance_status == "estimated").all()
        matrix = observed.covariance.to_numpy().reshape(3, 3)
        for i in range(3):
            for j in range(3):
                assert matrix[i, j] == float(
                    Fraction(sample["matrix"][i][j], sample["denominator"])
                )
        assert np.array_equal(matrix, matrix.T)
        assert np.diag(matrix).min() >= 0
        damaged = deepcopy(sample)
        damaged["matrix"][0][1] += 1
        assert not checked(executable, damaged)
        damaged = deepcopy(sample)
        damaged["denominator"] = population["denominator"]
        assert not checked(executable, damaged)
        damaged = deepcopy(sample)
        damaged["draws"][0].pop()
        assert not checked(executable, damaged)
    singleton = request(selected[:1], sample=True)
    assert not checked(executable, singleton)
    assert checked(executable, request(selected[:1], sample=False))
    singleton_status = conditioned_draw_covariance(
        selected[:1, None, :], np.full((1, 1), "valid"), ["a", "b", "c"]
    )
    assert (singleton_status.covariance_status == "insufficient_draws").all()
    assert singleton_status.covariance.isna().all()
    invalid = selected.copy()
    invalid[0, 0] = np.nan
    with pytest.raises(ValidationError, match="must be finite"):
        conditioned_draw_covariance(
            invalid[:, None, :], np.full((4, 1), "valid"), ["a", "b", "c"]
        )
    constant = np.array([[0.25, 0.5, 0.25], [0.5, 0.5, 0.0]])
    constant_witness = request(constant, sample=True)
    assert checked(executable, constant_witness)
    assert constant_witness["matrix"][1] == [0, 0, 0]


def test_larger_taxon_axis_uses_one_retained_population() -> None:
    configured = os.environ.get("BIJUX_LRA_FINITE_COVARIANCE_CHECKER")
    if configured is None:
        pytest.skip("compiled finite covariance checker not supplied")
    rng = np.random.default_rng(41)
    raw = rng.uniform(0.1, 1.0, size=(5, 1, 31))
    raw[2] = 0
    cover, status = condition_love_cover(raw, np.array([True]))
    selected = cover[status[:, 0] == "valid", 0, :]
    assert selected.shape == (4, 31)
    witness = request(selected, sample=True)
    assert checked(Path(configured), witness)
    taxa = [f"taxon_{i}" for i in range(31)]
    observed = conditioned_draw_covariance(cover, status, taxa)
    assert (observed.covariance_status == "estimated").all()
    assert (observed.valid_draws == 4).all()
    assert list(zip(observed.taxon_i, observed.taxon_j, strict=True)) == list(
        product(taxa, repeat=2)
    )
    matrix = observed.covariance.to_numpy().reshape(31, 31)
    for i, j in ((0, 0), (0, 1), (7, 9), (30, 30)):
        assert matrix[i, j] == float(
            Fraction(witness["matrix"][i][j], witness["denominator"])
        )
    with pytest.raises(ValidationError, match="taxon axes differ"):
        conditioned_draw_covariance(cover, status, taxa[:-1] + taxa[:1])


def test_row_sums_follow_represented_conditioned_closure_residuals() -> None:
    """Check synthetic conditioned values; the checker validates matrix and scale."""
    configured = os.environ.get("BIJUX_LRA_FINITE_COVARIANCE_CHECKER")
    if configured is None:
        pytest.skip("compiled finite covariance checker not supplied")
    executable = Path(configured)
    raw = np.array([[[1.0, 2.0, 4.0]], [[1.0, 3.0, 2.0]]])
    cover, status = condition_love_cover(raw, np.array([True]))
    assert (status == "valid").all()
    actual = cover[:, 0, :]
    exactly_closed = np.array([[0.25, 0.75], [0.5, 0.5]])
    for values, nonzero_expected in ((actual, True), (exactly_closed, False)):
        witness = request(values, sample=True)
        assert checked(executable, witness)
        draws = witness["draws"]
        matrix = witness["matrix"]
        count = len(draws)
        width = witness["width"]
        row_totals = [sum(row) for row in draws]
        residuals = [count * value - sum(row_totals) for value in row_totals]
        expected = [
            sum(
                (count * row[i] - sum(other[i] for other in draws)) * residual
                for row, residual in zip(draws, residuals, strict=True)
            )
            for i in range(width)
        ]
        assert [sum(row) for row in matrix] == expected
        assert any(value != 0 for value in expected) is nonzero_expected
        changed = deepcopy(witness)
        changed["matrix"][0][0] += 1
        assert not checked(executable, changed)
        changed = deepcopy(witness)
        changed["denominator"] += 1
        assert not checked(executable, changed)


def test_conditioned_covariance_cross_product_scales_match() -> None:
    """Compare real backends and the checker on represented synthetic draws."""
    from bijux_pollenomics_lra.reconstruction.covariance import (
        exact_binary64_sample_covariance,
        integer_binary64_sample_covariance,
    )

    configured = os.environ.get("BIJUX_LRA_FINITE_COVARIANCE_CHECKER")
    if configured is None:
        pytest.skip("compiled finite covariance checker not supplied")
    raw = np.array([[[1.0, 2.0, 4.0]], [[1.0, 3.0, 2.0]], [[1.0, 1.0, 2.0]]])
    cover, status = condition_love_cover(raw, np.array([True]))
    assert (status == "valid").all()
    values = cover[:, 0, :]
    witness = request(values, sample=True)
    assert checked(Path(configured), witness)
    fractions = [[Fraction.from_float(float(x)) for x in row] for row in values]
    scales = [
        max(row[i].denominator for row in fractions) for i in range(values.shape[1])
    ]
    assert len(set(scales)) > 1
    common = witness["scale"]
    n = len(fractions)
    expected_values = np.empty((values.shape[1], values.shape[1]))
    for i in range(values.shape[1]):
        for j in range(values.shape[1]):
            left = [int(row[i] * scales[i]) for row in fractions]
            right = [int(row[j] * scales[j]) for row in fractions]
            cross = n * sum(a * b for a, b in zip(left, right, strict=True)) - sum(
                left
            ) * sum(right)
            multiplier = (common // scales[i]) * (common // scales[j])
            assert witness["matrix"][i][j] == n * multiplier * cross
            expected = Fraction(cross, n * (n - 1) * scales[i] * scales[j])
            assert expected == Fraction(witness["matrix"][i][j], witness["denominator"])
            expected_values[i, j] = float(expected)
    exact = exact_binary64_sample_covariance(values)
    integer = integer_binary64_sample_covariance(values, max_operand_bits=2048)
    assert integer is not None
    np.testing.assert_array_equal(exact, expected_values)
    np.testing.assert_array_equal(integer, expected_values)
    assert integer_binary64_sample_covariance(values, max_operand_bits=1) is None
    tiny = np.array([[0.5, 0.0], [0.5, 1e-200]])
    tiny_exact = exact_binary64_sample_covariance(tiny)
    tiny_integer = integer_binary64_sample_covariance(tiny, max_operand_bits=2048)
    assert tiny_integer is not None
    np.testing.assert_array_equal(tiny_exact, tiny_integer)
    assert tiny_exact[0, 0] == 0.0 and np.isnan(tiny_exact[1, 1])
    changed = deepcopy(witness)
    changed["matrix"][0][1] += 1
    assert not checked(Path(configured), changed)
    changed = deepcopy(witness)
    changed["denominator"] += 1
    assert not checked(Path(configured), changed)


def test_love_workflow_full_covariance_matches_finite_certificate(
    tmp_path: Path,
) -> None:
    """Exercise synthetic inputs through LOVE; no retained-source claim is made."""
    import pandas as pd

    from bijux_pollenomics_lra.api import LoveConfig, run_love
    from bijux_pollenomics_lra.resources.examples import load_love_example

    configured = os.environ.get("BIJUX_LRA_FINITE_COVARIANCE_CHECKER")
    if configured is None:
        pytest.skip("compiled finite covariance checker not supplied")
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
    _, _, _, rings = load_love_example()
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
            repeats=6,
            stochastic=True,
            seed=42,
            retain_samples=True,
            ring_identity_profile="ordered-ring-id-v1",
        ),
    )
    cover = result.samples["cover"]
    statuses = result.auxiliary["cover_draw_status"].to_numpy()
    ring = 7
    selected = cover[statuses[:, ring] == "valid", ring, :]
    assert selected.shape == (6, 31)
    witness = request(selected, sample=True)
    executable = Path(configured)
    assert checked(executable, witness)

    # The checker binds this fraction-pair quadratic to the represented matrix;
    # the host's mapping from consumed binary64 values remains a premise.
    weights = [Fraction((-1 if i % 2 else 1) * (i + 1), i % 7 + 2) for i in range(31)]
    common = math.prod(weight.denominator for weight in weights)
    scaled = [weight.numerator * (common // weight.denominator) for weight in weights]
    numerator = sum(
        scaled[i] * witness["matrix"][i][j] * scaled[j]
        for i in range(31)
        for j in range(31)
    )
    represented = Fraction(numerator, witness["denominator"] * common * common)
    direct = sum(
        weights[i]
        * Fraction(witness["matrix"][i][j], witness["denominator"])
        * weights[j]
        for i in range(31)
        for j in range(31)
    )
    assert represented == direct and represented >= 0
    witness["weighted"] = {
        "weights": [
            {"numerator": item.numerator, "denominator": item.denominator}
            for item in weights
        ],
        "numerator": numerator,
        "denominator": witness["denominator"] * common * common,
    }
    assert checked(executable, witness)
    for mutate in (
        "zero_denominator",
        "missing_weight",
        "wrong_weight",
        "wrong_quadratic",
    ):
        changed = deepcopy(witness)
        if mutate == "zero_denominator":
            changed["weighted"]["weights"][0]["denominator"] = 0
        elif mutate == "missing_weight":
            changed["weighted"]["weights"].pop()
        elif mutate == "wrong_weight":
            changed["weighted"]["weights"][0]["numerator"] += 1
        else:
            changed["weighted"]["numerator"] += 1
        assert not checked(executable, changed)
    for malformed in (None, "invalid", {}, {"weights": []}):
        changed = deepcopy(witness)
        changed["weighted"] = malformed
        assert not checked(executable, changed)
    changed = deepcopy(witness)
    changed["weighted"]["weights"][0]["denominator"] = -1
    assert not checked(executable, changed)
    changed = deepcopy(witness)
    changed["weighted"]["denominator"] += 1
    assert not checked(executable, changed)
    changed = deepcopy(witness)
    changed["matrix"][0][1] += 1
    assert not checked(executable, changed)
    changed = deepcopy(witness)
    changed["denominator"] += 1
    assert not checked(executable, changed)
    rows = result.auxiliary["cover_draw_covariance"]
    saved = result.write(tmp_path / "love")
    persisted = pd.read_csv(
        saved / "aux_cover_draw_covariance.csv",
        index_col=0,
        float_precision="round_trip",
    )
    for table in (rows, persisted):
        selected_rows = table[table.ring == "ring_8"]
        assert selected_rows.shape[0] == 31 * 31
        assert list(
            zip(selected_rows.taxon_i, selected_rows.taxon_j, strict=True)
        ) == list(product(taxa, repeat=2))
        assert (selected_rows.covariance_status == "estimated").all()
        assert (selected_rows.valid_draws == len(selected)).all()
        expected = [
            float(Fraction(witness["matrix"][i][j], witness["denominator"]))
            for i in range(31)
            for j in range(31)
        ]
        np.testing.assert_array_equal(selected_rows.covariance.to_numpy(), expected)

    # Exercise the same actual workflow population with controlled exclusions;
    # the original run above did not itself produce failed draws.
    controlled = selected.copy()
    controlled[[1, 4]] = np.nan
    controlled_status = np.array(
        ["valid", "nonfinite", "valid", "valid", "zero_positive_mass", "valid"]
    )
    retained = controlled[controlled_status == "valid"]
    filtered_witness = request(retained, sample=True)
    assert checked(executable, filtered_witness)
    filtered_covariance = conditioned_draw_covariance(
        controlled[:, None, :], controlled_status[:, None], taxa
    )
    assert (filtered_covariance.valid_draws == 4).all()
    expected_filtered = [
        float(
            Fraction(filtered_witness["matrix"][i][j], filtered_witness["denominator"])
        )
        for i in range(31)
        for j in range(31)
    ]
    np.testing.assert_array_equal(
        filtered_covariance.covariance.to_numpy(), expected_filtered
    )


def test_conditioned_covariance_distinguishes_psd_from_two_draw_rank() -> None:
    raw = np.array([[[1, 1, 0]], [[1, 0, 1]], [[0, 1, 1]], [[0, 0, 0]]], dtype=float)
    cover, status = condition_love_cover(raw, np.array([True]))
    retained = cover[status[:, 0] == "valid", 0]
    assert retained.shape == (3, 3)
    two = request(retained[:2], sample=True)
    three = request(retained, sample=True)

    def minor(matrix: list[list[int]], i: int, j: int) -> int:
        return matrix[i][i] * matrix[j][j] - matrix[i][j] * matrix[j][i]

    target = [[2, -1, -1], [-1, 2, -1], [-1, -1, 2]]
    # The exact target is the Gram matrix of three pairwise difference vectors.
    factors = ((1, -1, 0), (1, 0, -1), (0, 1, -1))
    assert target == [
        [sum(row[i] * row[j] for row in factors) for j in range(3)] for i in range(3)
    ]
    assert all(value == 0 for value in map(sum, target))
    assert minor(target, 0, 1) > 0
    assert all(minor(two["matrix"], i, j) == 0 for i, j in ((0, 1), (0, 2), (1, 2)))
    assert max(two["matrix"][i][i] for i in range(3)) > 0
    assert minor(three["matrix"], 0, 1) > 0
    assert all(value == 0 for value in map(sum, three["matrix"]))
    assert three["matrix"] == [[3 * value for value in row] for row in target]
