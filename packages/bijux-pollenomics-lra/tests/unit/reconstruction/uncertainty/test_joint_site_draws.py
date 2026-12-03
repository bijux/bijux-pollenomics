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
