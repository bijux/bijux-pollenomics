"""Explicit multi-source draws retain site geometry and shared PPE identity."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.uncertainty.joint_site_draws import (
    PROFILE,
    joint_site_cover_draws,
)


def _inputs() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    counts = np.array([[9, 1], [1, 9]])
    deposition = np.array([[1.0, 2.0], [4.0, 1.0]])
    indices = np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
    count_draws = np.broadcast_to(counts, (4, 2, 2)).copy()
    ppe_draws = np.broadcast_to([1.0, 3.0], (4, 2)).copy()
    return counts, deposition, indices, count_draws, ppe_draws


def test_duplicate_sites_reuse_their_count_draw_and_geometry() -> None:
    counts, deposition, indices, count_draws, ppe_draws = _inputs()
    result = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        count_draws,
        ppe_draws,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    first = np.array([18.0, 2.0]) / np.array([1.0, 2.0]) / ppe_draws[0]
    last = np.array([2.0, 18.0]) / np.array([4.0, 1.0]) / ppe_draws[-1]
    np.testing.assert_allclose(result.cover_draws[0], first / first.sum())
    np.testing.assert_allclose(result.cover_draws[-1], last / last.sum())
    np.testing.assert_allclose(result.cover_draws[1], result.cover_draws[2])
    np.testing.assert_allclose(result.cover_draws.sum(axis=1), 1)
    np.testing.assert_allclose(result.mean_cover, result.cover_draws.mean(axis=0))
    assert result.profile == PROFILE
    assert not result.cover_draws.flags.writeable


def test_shared_parameter_and_count_draws_change_paired_cover() -> None:
    counts, deposition, indices, count_draws, ppe_draws = _inputs()
    baseline = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        count_draws,
        ppe_draws,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    count_draws[0, 0] = [8, 2]
    ppe_draws[1] = [2.0, 3.0]
    changed = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        count_draws,
        ppe_draws,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    assert changed.cover_draws[0, 0] < baseline.cover_draws[0, 0]
    assert changed.cover_draws[1, 0] < baseline.cover_draws[1, 0]
    np.testing.assert_array_equal(changed.cover_draws[2:], baseline.cover_draws[2:])


def test_changed_site_total_and_bad_site_index_are_refused() -> None:
    counts, deposition, indices, count_draws, ppe_draws = _inputs()
    count_draws[0, 0, 0] += 1
    with pytest.raises(ValidationError, match="totals"):
        joint_site_cover_draws(
            counts,
            deposition,
            indices,
            count_draws,
            ppe_draws,
            taxon_measured=np.ones_like(counts, dtype=bool),
        )
    count_draws[0, 0, 0] -= 1
    indices[0, 0] = 2
    with pytest.raises(ValidationError, match="identities"):
        joint_site_cover_draws(
            counts,
            deposition,
            indices,
            count_draws,
            ppe_draws,
            taxon_measured=np.ones_like(counts, dtype=bool),
        )


@pytest.mark.parametrize("dtype,large", [(np.float16, 2048), (np.float32, 16777216)])
@pytest.mark.parametrize("draw_dtype", [None, np.float64])
def test_public_joint_counts_reject_lost_grain_before_dtype_summation(
    dtype: Any, large: int, draw_dtype: Any
) -> None:
    from bijux_pollenomics_lra import joint_site_cover_draws as public_joint

    counts = np.array([[large, 1], [1, 1]], dtype=dtype)
    draws = np.broadcast_to(
        np.array([[large, 0], [1, 1]], dtype=draw_dtype or dtype), (2, 2, 2)
    ).copy()
    with pytest.raises(ValidationError, match="count totals"):
        public_joint(
            counts,
            np.ones((2, 2)),
            np.array([[0, 1], [0, 1]]),
            draws,
            np.ones((2, 2)),
            taxon_measured=np.ones((2, 2), dtype=bool),
        )
    draws[:, 0, 1] = 1
    result = public_joint(
        counts,
        np.ones((2, 2)),
        np.array([[0, 1], [0, 1]]),
        draws,
        np.ones((2, 2)),
        taxon_measured=np.ones((2, 2), dtype=bool),
    )
    expected = np.array([large + 1, 2], dtype=float) / (large + 3)
    np.testing.assert_allclose(
        result.cover_draws, np.tile(expected, (2, 1)), rtol=0, atol=1e-15
    )


@pytest.mark.parametrize("source", [np.uint64, np.float64])
def test_public_joint_count_totals_preserve_exact_supported_boundary(
    source: Any,
) -> None:
    from bijux_pollenomics_lra import joint_site_cover_draws as public_joint

    counts = np.array([[2**53 - 2, 1], [1, 1]], dtype=source)
    indices = np.array([[0, 1], [0, 1]])
    draws = np.broadcast_to(counts, (2, 2, 2)).copy()
    args = (counts, np.ones((2, 2)), indices, draws, np.ones((2, 2)))
    result = public_joint(*args, taxon_measured=np.ones((2, 2), dtype=bool))
    assert np.isfinite(result.cover_draws).all()
    invalid = counts.copy()
    invalid[0, 1] = 2
    with pytest.raises(ValidationError, match="count totals"):
        public_joint(invalid, *args[1:], taxon_measured=np.ones((2, 2), dtype=bool))


def test_joint_count_total_check_does_not_infer_structural_zero_support() -> None:
    counts = np.array([[5, 0], [0, 4]])
    draws = np.broadcast_to([[4, 1], [0, 4]], (2, 2, 2)).copy()
    result = joint_site_cover_draws(
        counts,
        np.ones((2, 2)),
        np.array([[0, 1], [0, 1]]),
        draws,
        np.ones((2, 2)),
        taxon_measured=np.ones((2, 2), dtype=bool),
    )
    np.testing.assert_allclose(result.cover_draws, [[4 / 9, 5 / 9]] * 2)


@pytest.mark.parametrize("field", ["source", "draw"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1.0, 0.5, float(2**53)])
def test_joint_count_validation_refuses_invalid_native_values(
    field: str, value: float
) -> None:
    counts, deposition, indices, count_draws, ppe = _inputs()
    counts, count_draws = counts.astype(float), count_draws.astype(float)
    if field == "source":
        counts[0, 0] = value
    else:
        count_draws[0, 0, 0] = value
    with pytest.raises(ValidationError, match="count totals"):
        joint_site_cover_draws(
            counts,
            deposition,
            indices,
            count_draws,
            ppe,
            taxon_measured=np.ones((2, 2), dtype=bool),
        )


@pytest.mark.parametrize("field", ["source", "draw"])
def test_joint_counts_refuse_unsigned_totals_without_integer_wrap(field: str) -> None:
    counts, deposition, indices, count_draws, ppe = _inputs()
    counts, count_draws = counts.astype(np.uint64), count_draws.astype(np.uint64)
    if field == "source":
        counts[0, 0] = np.iinfo(np.uint64).max
    else:
        count_draws[0, 0, 0] = np.iinfo(np.uint64).max
    with pytest.raises(ValidationError, match="count totals"):
        joint_site_cover_draws(
            counts,
            deposition,
            indices,
            count_draws,
            ppe,
            taxon_measured=np.ones((2, 2), dtype=bool),
        )


def test_unmeasured_taxon_is_refused_before_joint_resampling() -> None:
    counts, deposition, indices, count_draws, ppe_draws = _inputs()
    measured = np.ones_like(counts, dtype=bool)
    measured[0, 1] = False
    with pytest.raises(ValidationError) as error:
        joint_site_cover_draws(
            counts, deposition, indices, count_draws, ppe_draws, taxon_measured=measured
        )
    assert error.value.reason_code == "taxon_measurement_unresolved"


@pytest.mark.parametrize(
    "field",
    [
        "counts",
        "deposition",
        "site_indices",
        "count_draws",
        "ppe_draws",
        "taxon_measured",
    ],
)
@pytest.mark.parametrize("unresolved", [True, False])
def test_source_masks_are_checked_before_numeric_or_measurement_coercion(
    field: str, unresolved: bool
) -> None:
    names = ("counts", "deposition", "site_indices", "count_draws", "ppe_draws")
    values = dict(zip(names, _inputs(), strict=True))
    values["taxon_measured"] = np.ones_like(values["counts"], dtype=bool)
    expected = joint_site_cover_draws(**values)
    original = values[field]
    mask = np.zeros(original.shape, dtype=bool)
    mask.flat[0] = unresolved
    values[field] = np.ma.array(original, mask=mask)
    if unresolved:
        with pytest.raises(ValidationError, match=field + " contains masked"):
            joint_site_cover_draws(**values)
    else:
        actual = joint_site_cover_draws(**values)
        for name in ("cover_draws", "mean_cover", "covariance", "standard_error"):
            np.testing.assert_array_equal(
                getattr(actual, name), getattr(expected, name)
            )


def test_positive_draw_cover_that_rounds_to_zero_refuses_the_joint_result() -> None:
    counts = np.ones((2, 2))
    indices = np.array([[0, 1], [0, 1]])
    draws = np.broadcast_to(counts, (2, 2, 2))
    ppe = np.array([[1.0, 1.0], [1e200, 1e-200]])
    with pytest.raises(ValidationError, match="positive.*cover") as error:
        joint_site_cover_draws(
            counts,
            np.ones_like(counts),
            indices,
            draws,
            ppe,
            taxon_measured=np.ones_like(counts, dtype=bool),
        )
    assert error.value.reason_code == "joint_draw_positive_support_unresolved"


def test_zero_count_in_selected_sites_remains_a_true_zero() -> None:
    counts = np.ones((2, 2))
    indices = np.zeros((2, 2), dtype=int)
    draws = np.tile([[0, 2], [1, 1]], (2, 1, 1))
    result = joint_site_cover_draws(
        counts,
        np.ones_like(counts),
        indices,
        draws,
        np.ones((2, 2)),
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    np.testing.assert_array_equal(result.cover_draws[:, 0], 0)


def test_smallest_subnormal_cover_remains_admitted() -> None:
    counts = np.ones((2, 2))
    indices = np.array([[0, 1], [0, 1]])
    draws = np.broadcast_to(counts, (2, 2, 2))
    deposition = np.tile([4e15, 1.0], (2, 1))
    ppe = np.tile([1e308, 1.0], (2, 1))
    result = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        draws,
        ppe,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    np.testing.assert_array_equal(result.cover_draws[:, 0], np.nextafter(0.0, 1.0))


def test_positive_draw_mean_that_rounds_to_zero_refuses_the_joint_result() -> None:
    counts = np.ones((2, 2))
    indices = np.array([[0, 1], [0, 1]])
    draws = np.array([[[1, 1], [1, 1]], [[0, 2], [0, 2]]])
    deposition = np.tile([4e15, 1.0], (2, 1))
    ppe = np.tile([1e308, 1.0], (2, 1))
    with pytest.raises(ValidationError, match="positive.*mean") as error:
        joint_site_cover_draws(
            counts,
            deposition,
            indices,
            draws,
            ppe,
            taxon_measured=np.ones_like(counts, dtype=bool),
        )
    assert error.value.reason_code == "joint_draw_positive_support_unresolved"


def test_distinct_draws_with_zero_rounded_variance_refuse_result() -> None:
    counts = np.ones((2, 2))
    indices = np.array([[0, 1], [0, 1]])
    draws = np.broadcast_to(counts, (2, 2, 2))
    ppe = np.array([[1e200, 1.0], [5e199, 1.0]])
    with pytest.raises(ValidationError, match="distinct.*variance") as error:
        joint_site_cover_draws(
            counts,
            np.ones_like(counts),
            indices,
            draws,
            ppe,
            taxon_measured=np.ones_like(counts, dtype=bool),
        )
    assert error.value.reason_code == "joint_draw_variance_unresolved"


def test_identical_draws_remain_valid_zero_variance() -> None:
    counts = np.ones((2, 2))
    indices = np.array([[0, 1], [0, 1]])
    draws = np.broadcast_to(counts, (2, 2, 2))
    ppe = np.tile([1e200, 1.0], (2, 1))
    result = joint_site_cover_draws(
        counts,
        np.ones_like(counts),
        indices,
        draws,
        ppe,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    assert result.covariance[0, 0] == 0
    assert result.standard_error[0] == 0


def test_nonzero_subnormal_variance_remains_admitted() -> None:
    counts = np.ones((2, 2))
    indices = np.array([[0, 1], [0, 1]])
    draws = np.broadcast_to(counts, (2, 2, 2))
    ppe = np.array([[1e162, 1.0], [2e161, 1.0]])
    result = joint_site_cover_draws(
        counts,
        np.ones_like(counts),
        indices,
        draws,
        ppe,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    assert 0 < result.covariance[0, 0] < np.finfo(float).tiny
    assert result.standard_error[0] > 0


@pytest.mark.parametrize(
    "field", ["counts", "deposition", "site_indices", "count_draws", "ppe_draws"]
)
def test_mixed_boolean_and_numeric_source_values_are_refused(field: str) -> None:
    names = ("counts", "deposition", "site_indices", "count_draws", "ppe_draws")
    values: dict[str, Any] = dict(zip(names, _inputs(), strict=True))
    values["taxon_measured"] = np.ones_like(values["counts"], dtype=bool)
    source = values[field].astype(object)
    expected_value = 0 if field == "site_indices" else 1
    position = np.flatnonzero(source == expected_value)[0]
    source.flat[position] = bool(expected_value)
    values[field] = source.tolist()
    with pytest.raises(ValidationError, match="Boolean"):
        joint_site_cover_draws(**values)


@pytest.mark.parametrize(
    "field", ["counts", "deposition", "site_indices", "count_draws", "ppe_draws"]
)
def test_numeric_nested_lists_remain_admitted(field: str) -> None:
    names = ("counts", "deposition", "site_indices", "count_draws", "ppe_draws")
    values: dict[str, Any] = dict(zip(names, _inputs(), strict=True))
    values["taxon_measured"] = np.ones_like(values["counts"], dtype=bool)
    expected = joint_site_cover_draws(**values)
    values[field] = values[field].tolist()
    actual = joint_site_cover_draws(**values)
    np.testing.assert_array_equal(actual.cover_draws, expected.cover_draws)


def test_constant_cover_has_no_spurious_covariance() -> None:
    counts = np.ones((2, 3), dtype=int)
    number = 100
    target = np.column_stack((np.full(number, 0.1), np.resize([0.25, 0.4], number)))
    target = np.column_stack((target, 1 - target.sum(axis=1)))
    result = joint_site_cover_draws(
        counts,
        np.ones_like(counts, dtype=float),
        np.tile([0, 1], (number, 1)),
        np.tile(counts, (number, 1, 1)),
        1 / target,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    assert np.all(result.cover_draws[:, 0] == result.cover_draws[0, 0])
    np.testing.assert_array_equal(result.covariance[0], np.zeros(3))
    assert result.standard_error[0] == 0
    assert result.covariance_status == "exact_stored_binary64"


def test_joint_covariance_resolves_near_orthogonal_cancellation() -> None:
    from fractions import Fraction

    counts = np.ones((2, 3), dtype=int)
    ppe = np.array(
        [
            [4.999999999999997, 5.000000000000001, 1.6666666666666667],
            [3.3333333333333317, 5.000000000000003, 2.0000000000000004],
            [4.999999999999997, 3.333333333333335, 2.0000000000000004],
            [3.3333333333333317, 3.3333333333333335, 2.500000000000001],
        ]
    )
    result = joint_site_cover_draws(
        counts,
        np.ones((2, 3)),
        np.tile([0, 1], (4, 1)),
        np.tile(counts, (4, 1, 1)),
        ppe,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    x = [Fraction.from_float(float(v)) for v in result.cover_draws[:, 0]]
    y = [Fraction.from_float(float(v)) for v in result.cover_draws[:, 1]]
    expected = (sum(a * b for a, b in zip(x, y, strict=True)) - sum(x) * sum(y) / 4) / 3
    assert expected < 0
    assert result.covariance[0, 1] == float(expected)
    assert result.covariance[1, 0] == float(expected)


def test_joint_covariance_reports_budget_exhaustion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction.uncertainty import joint_site_draws

    monkeypatch.setattr(joint_site_draws, "JOINT_COVARIANCE_EXACT_WORK_BUDGET", 0)
    counts, deposition, indices, count_draws, ppe_draws = _inputs()
    result = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        count_draws,
        ppe_draws,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    assert result.covariance_status == "floating_point_unverified"
    np.testing.assert_array_equal(
        result.covariance, np.cov(result.cover_draws, rowvar=False, ddof=1)
    )


def test_joint_covariance_refuses_unrepresentable_cross_entry() -> None:
    counts = np.ones((2, 3), dtype=int)
    x = np.array([1, 2, 1, 2], dtype=float) * 1e-160
    y = np.array([1, 1, 2, 2], dtype=float) * 1e-160
    y[0] = np.nextafter(y[0], np.inf)
    ppe = 1 / np.column_stack((x, y, np.ones(4)))
    with pytest.raises(ValidationError) as error:
        joint_site_cover_draws(
            counts,
            np.ones((2, 3)),
            np.tile([0, 1], (4, 1)),
            np.tile(counts, (4, 1, 1)),
            ppe,
            taxon_measured=np.ones_like(counts, dtype=bool),
        )
    assert error.value.reason_code == "joint_draw_covariance_unresolved"


def test_budget_exhaustion_refuses_unverified_zero_between_varying_taxa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction.uncertainty import joint_site_draws

    monkeypatch.setattr(joint_site_draws, "JOINT_COVARIANCE_EXACT_WORK_BUDGET", 0)
    counts = np.ones((2, 3), dtype=int)
    x = np.array([0.125, 0.25, 0.125, 0.25])
    y = np.array([0.125, 0.125, 0.25, 0.25])
    ppe = 1 / np.column_stack((x, y, 1 - x - y))
    with pytest.raises(ValidationError) as error:
        joint_site_cover_draws(
            counts,
            np.ones((2, 3)),
            np.tile([0, 1], (4, 1)),
            np.tile(counts, (4, 1, 1)),
            ppe,
            taxon_measured=np.ones_like(counts, dtype=bool),
        )
    assert error.value.reason_code == "joint_draw_covariance_unresolved"


@pytest.mark.parametrize("dtype", [np.float16, np.float32, np.float64, np.longdouble])
def test_constant_joint_draw_mean_retains_the_stored_row(dtype: Any) -> None:
    counts = np.array([[1, 2], [1, 2]], dtype=dtype)
    indices = np.zeros((10_000, 2), dtype=np.int64)
    draws = np.broadcast_to(counts, (10_000, 2, 2))
    ppe = np.ones((10_000, 2), dtype=dtype)
    result = joint_site_cover_draws(
        counts,
        np.ones((2, 2), dtype=dtype),
        indices,
        draws,
        ppe,
        taxon_measured=np.ones((2, 2), dtype=bool),
    )
    np.testing.assert_array_equal(result.mean_cover, result.cover_draws[0])
    np.testing.assert_array_equal(result.standard_error, [0, 0])
    assert result.mean_cover.dtype.itemsize >= np.dtype(np.float64).itemsize
    tolerance = max(1e-12, np.finfo(result.cover_draws.dtype).eps * 2)
    assert abs(float(result.mean_cover.sum()) - 1) <= tolerance
    assert np.all(result.mean_cover >= result.cover_draws.min(axis=0))
    assert np.all(result.mean_cover <= result.cover_draws.max(axis=0))


def test_nearly_constant_draw_mean_stays_in_hull_without_rescaling() -> None:
    from math import fsum

    from bijux_pollenomics_lra.reconstruction.uncertainty.joint_site_draws import (
        _mean_closed_draws,
    )

    row = np.array([1 / 3, 2 / 3])
    closed = np.tile(row, (10_000, 1))
    closed[-1, 0] = np.nextafter(row[0], 1.0)
    closed[-1, 1] = 1.0 - closed[-1, 0]
    expected = np.array([fsum(column) / len(column) for column in closed.T])
    mean = _mean_closed_draws(closed)
    np.testing.assert_array_equal(mean, expected)
    assert np.all(mean >= closed.min(axis=0))
    assert np.all(mean <= closed.max(axis=0))
    assert abs(mean.sum() - 1) <= 1e-12


def test_varying_joint_draw_mean_respects_actual_component_hulls() -> None:
    counts = np.array([[1, 2], [1, 2]], dtype=np.float32)
    indices = np.zeros((10_000, 2), dtype=np.int64)
    draws = np.broadcast_to(counts, (10_000, 2, 2)).copy()
    draws[::2, 0] = [2, 1]
    result = joint_site_cover_draws(
        counts,
        np.ones((2, 2), dtype=np.float32),
        indices,
        draws,
        np.ones((10_000, 2), dtype=np.float32),
        taxon_measured=np.ones((2, 2), dtype=bool),
    )
    assert np.all(result.mean_cover >= result.cover_draws.min(axis=0))
    assert np.all(result.mean_cover <= result.cover_draws.max(axis=0))
    assert abs(result.mean_cover.sum() - 1) <= 1e-6
    np.testing.assert_allclose(result.mean_cover, [0.5, 0.5], rtol=0, atol=3e-8)


def test_wider_longdouble_near_constant_mean_preserves_hull() -> None:
    from bijux_pollenomics_lra.reconstruction.uncertainty.joint_site_draws import (
        _mean_closed_draws,
    )

    if np.finfo(np.longdouble).nmant <= np.finfo(np.float64).nmant:
        pytest.skip("host longdouble has no additional mantissa precision")
    first = np.longdouble(1) / np.longdouble(3)
    row = np.array([first, np.longdouble(1) - first], dtype=np.longdouble)
    closed = np.tile(row, (10_000, 1))
    closed[-1, 0] = np.nextafter(first, np.longdouble(1))
    closed[-1, 1] = np.longdouble(1) - closed[-1, 0]
    mean = _mean_closed_draws(closed)
    assert mean.dtype == np.dtype(np.longdouble)
    assert np.all(mean >= closed.min(axis=0))
    assert np.all(mean <= closed.max(axis=0))
    assert abs(mean.sum() - 1) <= 1e-12


def test_shared_ppe_changes_mean_and_contrast_variation() -> None:
    """A shared calibration changes both sites within the same realization."""
    counts = np.array([[9, 1], [1, 9]])
    deposition = np.ones((2, 2))
    indices = np.array([[0, 0], [1, 1], [0, 0], [1, 1]])
    count_draws = np.broadcast_to(counts, (4, 2, 2)).copy()
    productivity = np.array([[1.0, 1.0], [1.0, 1.0], [3.0, 1.0], [3.0, 1.0]])
    result = joint_site_cover_draws(
        counts,
        deposition,
        indices,
        count_draws,
        productivity,
        taxon_measured=np.ones_like(counts, dtype=bool),
    )
    # Each repeated-site output isolates that site's response to a shared PPE.
    first = result.cover_draws[[0, 2], 0]
    second = result.cover_draws[[1, 3], 0]
    np.testing.assert_allclose(first, [9 / 10, 3 / 4], rtol=0, atol=1e-15)
    np.testing.assert_allclose(second, [1 / 10, 1 / 28], rtol=0, atol=1e-15)
    shared_means = (first + second) / 2
    opposed_means = (first + second[::-1]) / 2
    shared_contrasts = first - second
    opposed_contrasts = first - second[::-1]
    assert np.var(shared_means) > np.var(opposed_means)
    assert np.var(shared_contrasts) < np.var(opposed_contrasts)
