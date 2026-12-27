"""Conditional computed-covariance precision and support controls."""

from fractions import Fraction
from itertools import permutations

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.covariance_precision import (
    PropagatedBlock,
    _lower_scale,
    midpoint_for_psd,
    propagate_block,
    validate_block,
)


def test_psd_scale_lower_bound_accounts_for_each_rounded_operation() -> None:
    variances = np.array([1.4081921795057448e20, 1.8136918697292e103])
    bound = _lower_scale(variances)[0, 1]
    exact = Fraction.from_float(float(variances[0])) * Fraction.from_float(
        float(variances[1])
    )
    assert Fraction.from_float(float(bound)) ** 2 <= exact


def test_final_stage_underflow_is_covered_without_later_amplification() -> None:
    block = propagate_block(np.array([[1e-310]]), np.array([[1.0]]))
    assert block.value[0, 0] == 0.0
    assert block.arithmetic[0, 0] > 0.0
    validate_block(block)


def test_rank_one_cancellation_and_input_asymmetry_are_supported() -> None:
    q = np.ones(3) / 3
    j = -(np.eye(3) - q[:, None]) * q[None, :]
    v = np.array([1.0, 2.0, 3.0])
    c = np.outer(v, v)
    for axis in permutations(range(3)):
        order = list(axis)
        block = propagate_block(j[np.ix_(order, order)], c[np.ix_(order, order)])
        validate_block(block)
        np.testing.assert_array_equal(
            block.value,
            (j[np.ix_(order, order)] @ c[np.ix_(order, order)])
            @ j[np.ix_(order, order)].T,
        )
    c = np.diag([0.02, 0.03, 0.04])
    c[0, 1] = 0.005
    c[1, 0] = 0.00500000000001
    for axis in permutations(range(3)):
        order = list(axis)
        block = propagate_block(j[np.ix_(order, order)], c[np.ix_(order, order)])
        validate_block(block)
        assert np.any(block.input_asymmetry > 0)


def test_subnormal_amplification_refused_and_supported_tiny_retained() -> None:
    eta = float.fromhex("0x0.0000000000001p-1022")
    j = np.diag([1.49, float(2**52)])
    c = eta * np.array([[20.0, 1.0], [1.0, 20.0]])
    with pytest.raises(ValidationError, match="intermediate product precision"):
        propagate_block(j, c)
    j = np.array([[0.03, 0.02], [0.02, -0.04]])
    c = np.diag([0.0, 1e-310])
    validate_block(propagate_block(j, c))


def test_inactive_axes_and_structural_zero_are_preserved() -> None:
    eta = float.fromhex("0x0.0000000000001p-1022")
    j = np.array([[1.0, 0.0]])
    c = np.array([[1.0, eta], [eta, 20 * eta]])
    block = propagate_block(j, c)
    validate_block(block)
    np.testing.assert_array_equal(block.value, [[1.0]])
    empty = propagate_block(np.ones((2, 2)), np.zeros((2, 2)))
    validate_block(empty)
    np.testing.assert_array_equal(empty.arithmetic, np.zeros((2, 2)))
    np.testing.assert_array_equal(empty.input_asymmetry, np.zeros((2, 2)))


def test_midpoint_handles_overflow_subnormal_and_nonrepresentability() -> None:
    eta = float.fromhex("0x0.0000000000001p-1022")
    large = np.finfo(float).max
    m = np.array([[large, eta], [2 * eta, large]])
    result = midpoint_for_psd(m)
    assert result[0, 0] == large
    assert result[0, 1] == result[1, 0] == 2 * eta
    with pytest.raises(ValidationError, match="midpoint is not representable"):
        midpoint_for_psd(np.array([[1.0, eta], [0.0, 1.0]]))


def test_psd_midpoint_and_near_threshold_refusal_across_axis_orders() -> None:
    d = 4e-12
    m = np.array(
        [[1.0, -0.5 + d, -0.5 - d], [-0.5 - d, 1.0, -0.5], [-0.5 + d, -0.5, 1.0]]
    )
    for axis in permutations(range(3)):
        ordered = m[np.ix_(axis, axis)]
        validate_block(PropagatedBlock(ordered, np.zeros((3, 3)), np.ones((3, 3))))
    borderline = np.array([[1.0, 1.0 + 9.99e-13], [1.0 + 9.99e-13, 1.0]])
    with pytest.raises(ValidationError, match="PSD precision is unresolved"):
        validate_block(PropagatedBlock(borderline, np.zeros((2, 2)), np.zeros((2, 2))))


def test_material_asymmetry_and_indefinite_matrix_refuse() -> None:
    with pytest.raises(ValidationError, match="symmetric"):
        validate_block(
            PropagatedBlock(
                np.array([[1.0, 1e-15], [0.0, 1.0]]), np.zeros((2, 2)), np.zeros((2, 2))
            )
        )
    with pytest.raises(ValidationError, match="PSD"):
        validate_block(
            PropagatedBlock(
                np.array([[1.0, 2.0], [2.0, 1.0]]), np.zeros((2, 2)), np.zeros((2, 2))
            )
        )


def test_uncertainty_never_licenses_materially_indefinite_midpoint() -> None:
    for cross, uncertainty in ((1.8, 0.9), (1.0 + 1e-9, 1e-9)):
        matrix = np.array([[1.0, cross], [cross, 1.0]])
        error = np.array([[0.0, uncertainty], [uncertainty, 0.0]])
        for order in permutations(range(2)):
            with pytest.raises(ValidationError, match="PSD"):
                validate_block(
                    PropagatedBlock(
                        matrix[np.ix_(order, order)],
                        error[np.ix_(order, order)],
                        np.zeros((2, 2)),
                    )
                )


def test_zero_row_requires_its_own_supported_component_scale() -> None:
    zero = np.zeros((2, 2))
    cases = (
        PropagatedBlock(-np.eye(2), 2 * np.eye(2), zero),
        PropagatedBlock(
            np.diag([-1.0, 1e188]),
            np.diag([2.0, 1.0]),
            zero,
            np.diag([2.0, 1e188]),
        ),
        PropagatedBlock(
            np.array([[0.0, 1.0], [1.0, 1.0]]),
            np.array([[0.0, 2.0], [2.0, 0.0]]),
            zero,
        ),
    )
    for block in cases:
        with pytest.raises(ValidationError, match="zero-row precision"):
            validate_block(block)
    validate_block(PropagatedBlock(zero, zero, zero))


def test_zero_row_support_ratio_rounds_outward_at_cutoff() -> None:
    scale = 1.3129580136568944
    error = 1.3129580136568944e-10
    assert Fraction.from_float(error) / Fraction.from_float(
        scale
    ) > Fraction.from_float(1e-10)
    with pytest.raises(ValidationError, match="zero-row precision"):
        validate_block(
            PropagatedBlock(
                np.array([[-error / 2]]),
                np.array([[error]]),
                np.zeros((1, 1)),
                np.array([[scale]]),
            )
        )


def test_strict_numpy_error_state_is_preserved() -> None:
    j = np.array([[0.03, 0.02], [0.02, -0.04]])
    c = np.diag([0.0, 1e-310])
    with np.errstate(all="raise"):
        validate_block(propagate_block(j, c))
        assert np.geterr()["under"] == "raise"


def test_accumulation_preserves_values_and_component_error() -> None:
    from bijux_pollenomics_lra.reconstruction.covariance_precision import sum_blocks

    a = propagate_block(np.eye(2), np.diag([0.2, 0.3]))
    b = propagate_block(np.eye(2), np.diag([0.4, 0.5]))
    total = sum_blocks((a, b))
    np.testing.assert_array_equal(total.value, a.value + b.value)
    assert np.all(total.arithmetic >= a.arithmetic + b.arithmetic)
    validate_block(total)
    with pytest.raises(ValidationError, match="requires blocks"):
        sum_blocks(())


def test_ppe_derivative_refuses_lost_nonzero_but_preserves_zero() -> None:
    from bijux_pollenomics_lra.reconstruction.covariance_precision import ppe_jacobian

    closure = np.eye(2)
    result = ppe_jacobian(closure, np.array([0.5, 0.0]), np.ones(2))
    np.testing.assert_array_equal(result, [[-0.5, 0.0], [0.0, 0.0]])
    with pytest.raises(ValidationError, match="derivative precision"):
        ppe_jacobian(closure, np.array([1e-320, 0.0]), np.ones(2))
