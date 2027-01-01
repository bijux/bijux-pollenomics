"""Consumer controls for the conditional covariance precision policy."""

from collections.abc import Callable
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import permutations
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra import api
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.covariance_precision import propagate_block
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.reconstruction.joint_fixed_site_covariance import (
    ConditionalResultInput,
    CountSupport,
    joint_fixed_site_covariance,
)


def _consumers(
    counts: np.ndarray[Any, Any],
    deposition: np.ndarray[Any, Any],
    ppe: np.ndarray[Any, Any],
    covariance: np.ndarray[Any, Any],
    order: tuple[int, ...],
) -> tuple[Callable[[], Any], ...]:
    index = list(order)
    axes = tuple("abc"[i] for i in order)
    counts, deposition, ppe = counts[index], deposition[index], ppe[index]
    covariance = covariance[np.ix_(index, index)]
    measured = np.ones(len(axes), dtype=bool)
    observation = api.AliquotCountInput(
        "sample", 1, 2, 1, "a" * 64, axes, counts, measured
    )
    result = api.AliquotResultInput("result", ("sample",), axes, deposition)
    joint = ConditionalResultInput(
        "result",
        CountSupport(1, 2, 3, 0, 100, "a" * 64),
        axes,
        counts,
        deposition,
        measured,
    )
    return (
        lambda: api.joint_aliquot_covariance(
            (observation,),
            (result,),
            parameter_ids=axes,
            ppe=ppe,
            ppe_covariance=covariance,
            assume_distinct_aliquot_count_independence=True,
            assume_count_ppe_independence=True,
        ),
        lambda: fixed_site_cover_covariance(
            counts[None, :],
            deposition[None, :],
            ppe,
            covariance,
            taxon_measured=measured[None, :],
        ),
        lambda: joint_fixed_site_covariance(
            (joint,),
            parameter_ids=axes,
            ppe=ppe,
            ppe_covariance=covariance,
            assume_disjoint_window_count_independence=True,
            assume_distinct_unit_count_independence=True,
        ),
    )


@pytest.mark.parametrize("order", tuple(permutations(range(3))))
def test_actual_consumers_preserve_supported_and_refuse_unsupported_precision(
    order: tuple[int, ...],
) -> None:
    eta = float.fromhex("0x0.0000000000001p-1022")
    asymmetric = np.diag([0.02, 0.03, 0.04])
    asymmetric[0, 1], asymmetric[1, 0] = 0.005, 0.00500000000001
    inactive = np.array([[1.0, eta, 0.0], [eta, 20 * eta, 0.0], [0.0, 0.0, 0.0]])
    cases = (
        (np.array([42, 87, 96]), np.ones(3), np.ones(3), np.diag([0.02, 0.03, 0.04])),
        (
            np.ones(3),
            np.ones(3),
            np.ones(3),
            np.outer([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]),
        ),
        (np.array([0, 1, 0]), np.ones(3), np.ones(3), np.zeros((3, 3))),
        (np.ones(3), np.ones(3), np.ones(3), np.diag([0.0, 1e-310, 0.0])),
        (np.ones(3), np.ones(3), np.ones(3), asymmetric),
        (np.array([1, 0, 1]), np.ones(3), np.ones(3), inactive),
    )
    for counts, deposition, ppe, covariance in cases:
        before = covariance.copy()
        for consume in _consumers(counts, deposition, ppe, covariance, order):
            product = consume()
            assert np.isfinite(product.ppe_covariance).all()
        np.testing.assert_array_equal(covariance, before)
    stress = (
        np.ones(3),
        np.array([1e120, 1.0, 1e-200]),
        np.array([1.0, 1e-200, 1.0]),
        np.diag([0.0, 1e-210, 0.0]),
    )
    for consume in _consumers(*stress, order):
        with pytest.raises(ValidationError, match="precision"):
            consume()


@pytest.mark.parametrize("order", tuple(permutations(range(2))))
def test_dominant_share_uses_the_positive_complement(order: tuple[int, ...]) -> None:
    ppe = np.array([1.5e-16, 1.0])
    variance = 1e-34
    ratio = Fraction.from_float(float(ppe[0]))
    derivative = -1 / (1 + ratio) ** 2
    exact_variance = derivative**2 * Fraction.from_float(variance)
    exact_count_variance = Fraction(1, 2) * (2 * ratio * derivative) ** 2
    for consume in _consumers(
        np.array([1, 1]), np.ones(2), ppe, np.diag([variance, 0.0]), order
    ):
        result = consume()
        np.testing.assert_allclose(
            result.ppe_covariance,
            float(exact_variance) * np.array([[1.0, -1.0], [-1.0, 1.0]]),
            rtol=2e-15,
            atol=0,
        )
        np.testing.assert_allclose(
            result.counting_covariance,
            float(exact_count_variance) * np.array([[1.0, -1.0], [-1.0, 1.0]]),
            rtol=2e-15,
            atol=0,
        )
        for covariance in (result.counting_covariance, result.ppe_covariance):
            np.testing.assert_array_equal(covariance[0, :], -covariance[1, :])


def test_common_ppe_scale_has_zero_source_sensitivity_with_roundoff_enclosed() -> None:
    ppe = np.array([1.0, 3.0])
    covariance = np.outer(ppe, ppe) / 64
    exact_cover = Fraction(23, 52)
    slope = exact_cover * (1 - exact_cover)
    exact_ppe_sensitivity = -slope + (slope / 3) * 3
    assert exact_ppe_sensitivity == 0
    aliquot, fixed, joint = (
        consume()
        for consume in _consumers(
            np.array([23, 87]), np.ones(2), ppe, covariance, (0, 1)
        )
    )
    for product in (aliquot, joint):
        represented = sum(
            (
                Fraction.from_float(float(value)) * weight
                for value, weight in zip(product.ppe_jacobian[0], (1, 3), strict=True)
            ),
            start=Fraction(),
        )
        represented_variance = represented**2 / 64
        block = propagate_block(product.ppe_jacobian, covariance)
        center = Fraction.from_float(float(product.ppe_covariance[0, 0]))
        radius = Fraction.from_float(float(block.arithmetic[0, 0]))
        assert abs(center - represented_variance) <= radius
        assert abs(center) <= radius + represented_variance
    np.testing.assert_array_equal(fixed.ppe_covariance, joint.ppe_covariance)


def test_ppe_covariance_distinguishes_admitted_zero_and_invalid_negative() -> None:
    counts, deposition, ppe = np.array([23, 87]), np.ones(2), np.ones(2)
    for consume in _consumers(counts, deposition, ppe, np.zeros((2, 2)), (0, 1)):
        np.testing.assert_array_equal(consume().ppe_covariance, 0)
    small_negative = -np.finfo(np.float64).smallest_subnormal
    for consume in _consumers(
        counts, deposition, ppe, np.diag([small_negative, 0]), (0, 1)
    ):
        with pytest.raises(ValidationError, match="covariance"):
            consume()


@pytest.mark.parametrize("sign", (-1, 1))
def test_ppe_covariance_refuses_nonzero_lost_on_narrowing(sign: int) -> None:
    wide_tiny = np.finfo(np.longdouble).smallest_subnormal
    if not wide_tiny < np.finfo(np.float64).smallest_subnormal:
        pytest.skip("NumPy longdouble has no wider exponent range")
    covariance = np.diag(np.array([sign * wide_tiny, 0], dtype=np.longdouble))
    assert covariance[0, 0] != 0
    for consume in _consumers(
        np.array([1, 1]), np.ones(2), np.array([1e-200, 3e-200]), covariance, (0, 1)
    ):
        with pytest.raises(
            ValidationError, match="precision lost at binary64 admission"
        ):
            consume()


def test_unequal_scale_cross_covariance_has_nonzero_exact_reference() -> None:
    factors = [
        Fraction(1, 1) / (Fraction.from_float(k) * Fraction.from_float(p))
        for k, p in zip([1e120, 1.0, 1e-200], [1.0, 1e-200, 1.0], strict=True)
    ]
    total = sum(factors)
    q0, q1 = factors[0] / total, factors[1] / total
    p1 = Fraction.from_float(1e-200)
    cross = (q0 * q1 / p1) * (-(1 - q1) * q1 / p1) * Fraction.from_float(1e-210)
    assert cross < 0
    assert -6.3e-132 < float(cross) < -6.2e-132


@pytest.mark.parametrize("order", tuple(permutations(range(3))))
def test_shared_aliquot_with_varying_geometry_remains_supported(
    order: tuple[int, ...],
) -> None:
    axes = tuple("abc"[i] for i in order)
    counts = np.array([42, 87, 96])[list(order)]
    mask = np.ones(3, dtype=bool)
    observation = api.AliquotCountInput("sample", 1, 2, 1, "a" * 64, axes, counts, mask)
    results = tuple(
        api.AliquotResultInput(
            f"result-{i}",
            ("sample",),
            axes,
            np.array([2.49, 3.15, 2.92 * (1 + i * 0.001)])[list(order)],
        )
        for i in range(8)
    )
    ppe = np.array([2.77, 2.62, 2.78])[list(order)]
    covariance = np.diag(np.array([0.02, 0.03, 0.04])[list(order)])
    product = api.joint_aliquot_covariance(
        (observation,),
        results,
        parameter_ids=axes,
        ppe=ppe,
        ppe_covariance=covariance,
        assume_distinct_aliquot_count_independence=True,
        assume_count_ppe_independence=True,
    )
    assert product.total_covariance.shape == (24, 24)
    assert np.isfinite(product.total_covariance).all()


@pytest.mark.parametrize("control", ["fraction", "negative", "too-large"])
def test_covariance_entry_points_check_native_count_dtype(control: str) -> None:
    one, two, zero = (np.longdouble(n) for n in (1, 2, 0))
    if (
        control != "too-large"
        and np.finfo(np.longdouble).nmant <= np.finfo(np.float64).nmant
    ):
        pytest.skip("requires a wider native floating point count dtype")
    values = {
        "fraction": np.nextafter(one, two),
        "negative": np.nextafter(zero, -one),
        "too-large": np.longdouble(2**53),
    }
    counts = np.array([values[control], two], dtype=np.longdouble)
    for evaluate in _consumers(
        counts, np.ones(2), np.ones(2), np.zeros((2, 2)), (0, 1)
    ):
        with pytest.raises(ValidationError, match="exact nonnegative panel integers"):
            evaluate()


def test_representable_error_with_unrepresentable_variance_is_refused() -> None:
    with localcontext() as context:
        context.prec = 80
        a, b = Decimal("1e100"), Decimal("1e-100")
        derivative = a * b / (a + b) ** 2
        variance = 2 * derivative**2
        assert float(variance) == 0
        assert float(variance.sqrt()) == pytest.approx(
            1.414213562373095e-200, rel=1e-12, abs=0
        )
    for evaluate in _consumers(
        np.ones(2), np.array([1e-100, 1e100]), np.ones(2), np.zeros((2, 2)), (0, 1)
    ):
        with pytest.raises(ValidationError, match="marginal variance lost resolution"):
            evaluate()
    for evaluate in _consumers(
        np.array([1.0, 0.0]), np.ones(2), np.ones(2), np.zeros((2, 2)), (0, 1)
    ):
        np.testing.assert_array_equal(evaluate().counting_covariance, 0.0)
