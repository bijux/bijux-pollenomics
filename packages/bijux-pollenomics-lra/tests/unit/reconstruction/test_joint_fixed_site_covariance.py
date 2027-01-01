"""Source-shaped repeated support and independent derivative/covariance controls."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal, localcontext
from typing import Any, cast

import numpy as np
from numpy.typing import ArrayLike, NDArray
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.joint_fixed_site_covariance import (
    ConditionalResultInput,
    CountSupport,
    JointFixedSiteCovariance,
    joint_fixed_site_covariance,
)


def observation(
    result_id: str = "a",
    *,
    support: CountSupport | None = None,
    deposition: tuple[float, float] = (1.0, 1.0),
) -> ConditionalResultInput:
    return ConditionalResultInput(
        result_id,
        support or CountSupport(37925, 52082, 37160, 0, 100, "a" * 64),
        ("parameter-row/Betula", "parameter-row/Pinus"),
        np.array([30, 70]),
        np.array(deposition),
        np.array([True, True]),
    )


def evaluate(
    *rows: ConditionalResultInput,
    parameters: tuple[str, ...] = ("parameter-row/Betula", "parameter-row/Pinus"),
    ppe: ArrayLike = (1.0, 1.0),
    covariance: NDArray[Any] | None = None,
    windows: bool = True,
    units: bool = True,
) -> JointFixedSiteCovariance:
    return joint_fixed_site_covariance(
        tuple(rows),
        parameter_ids=parameters,
        ppe=np.array(ppe),
        ppe_covariance=np.diag([0.01, 0.04]) if covariance is None else covariance,
        assume_disjoint_window_count_independence=windows,
        assume_distinct_unit_count_independence=units,
    )


def test_joint_fixed_refuses_cross_scale_covariance_asymmetry() -> None:
    axis = ("a", "b", "c")
    ppe = np.array([1.0, 1e-200, 1.0])
    deposition = np.array([1e120, 1.0, 1e-200])
    covariance = np.diag([0.0, 1e-210, 0.0])
    row = ConditionalResultInput(
        "result",
        CountSupport(1, 2, 3, 0, 100, "a" * 64),
        axis,
        np.ones(3, dtype=int),
        deposition,
        np.ones(3, dtype=bool),
    )
    with localcontext() as context:
        context.prec = 400
        factors = [
            Decimal(1) / (Decimal.from_float(float(k)) * Decimal.from_float(float(p)))
            for k, p in zip(deposition, ppe, strict=True)
        ]
        total = sum(factors)
        q0, q1 = factors[0] / total, factors[1] / total
        h01 = q0 * q1 / Decimal.from_float(float(ppe[1]))
        h11 = -(1 - q1) * q1 / Decimal.from_float(float(ppe[1]))
        expected = float(h01 * h11 * Decimal.from_float(float(covariance[1, 1])))
    assert -1e-131 < expected < -1e-132
    from bijux_pollenomics_lra.api import joint_fixed_site_covariance as public_owner

    with pytest.raises(
        ValidationError, match="precision|covariance is not finite symmetric"
    ):
        public_owner(
            (row,),
            parameter_ids=axis,
            ppe=ppe,
            ppe_covariance=covariance,
            assume_disjoint_window_count_independence=True,
            assume_distinct_unit_count_independence=True,
        )


def test_joint_fixed_accepts_ordinary_roundoff_and_structural_zero() -> None:
    axis = ("a", "b", "c")
    row = ConditionalResultInput(
        "result",
        CountSupport(1, 2, 3, 0, 100, "a" * 64),
        axis,
        np.array([42, 87, 96]),
        np.array([2.491962970195935, 3.1546295150966794, 2.921083592493548]),
        np.ones(3, dtype=bool),
    )
    factors = np.array(
        [
            [-0.3943520554588936, -0.8624048655156082, -2.032552427456725],
            [1.4104234840116703, -0.047632237192333934, 2.5223274107494347],
            [0.8262182491746161, 0.27778052697538275, -0.6574310585061062],
        ]
    )
    out = evaluate(
        row,
        parameters=axis,
        ppe=(2.7715263253243707, 2.6230628527937885, 2.7792415984316587),
        covariance=factors @ factors.T,
    )
    np.testing.assert_allclose(
        out.ppe_covariance, out.ppe_covariance.T, rtol=1e-12, atol=0
    )
    zero = replace(observation(), counts=np.array([0, 1]))
    out = evaluate(zero, covariance=np.zeros((2, 2)))
    np.testing.assert_array_equal(out.total_covariance, np.zeros((2, 2)))


def test_joint_derivative_survives_underflowing_intermediate_product() -> None:
    count = 2**52
    row = replace(
        observation(deposition=(1.7e308, 1.7e308)),
        counts=np.array([1, count]),
    )
    out = evaluate(
        row,
        replace(row, result_id="repeat"),
        ppe=(1.0, 1.0),
        covariance=np.zeros((2, 2)),
    )
    with localcontext() as context:
        context.prec = 80
        expected = float(-Decimal(1) / Decimal(1 + count) ** 2)
    assert out.count_jacobian[0, 1] == pytest.approx(expected, rel=1e-12, abs=0)
    assert out.count_jacobian[2, 1] == pytest.approx(expected, rel=1e-12, abs=0)
    assert out.distinct_count_supports == 1


def test_joint_derivatives_preserve_small_diagonal_after_closure_rounding() -> None:
    row = replace(observation(deposition=(1e30, 1.0)), counts=np.array([1, 1]))
    out = evaluate(row, ppe=(1.0, 1.0), covariance=np.zeros((2, 2)))
    with localcontext() as context:
        context.prec = 80
        small = Decimal(1) / Decimal.from_float(1e30)
        expected = float(small / (1 + small) ** 2)
    assert out.count_jacobian[1, 1] == pytest.approx(expected, rel=1e-12, abs=0)
    assert out.ppe_jacobian[1, 1] == pytest.approx(-expected, rel=1e-12, abs=0)


def test_joint_refuses_nonzero_derivative_lost_in_final_division() -> None:
    axis = ("a", "b", "c")
    row = ConditionalResultInput(
        "result",
        CountSupport(1, 2, 3, 0, 100, "a" * 64),
        axis,
        np.array([1, 1, 0]),
        np.array([1e10, 1e-300, 1.0]),
        np.ones(3, dtype=bool),
    )
    with pytest.raises(ValidationError, match="count derivative is not representable"):
        evaluate(row, parameters=axis, ppe=(1, 1, 1), covariance=np.zeros((3, 3)))


def test_joint_separates_exact_zero_and_lost_variance() -> None:
    zero = replace(observation(), counts=np.array([0, 1]))
    assert evaluate(zero, covariance=np.zeros((2, 2))).cover[0] == 0
    small = replace(observation(deposition=(1e300, 1e-10)), counts=np.array([1, 1]))
    with pytest.raises(ValidationError, match="marginal variance lost resolution"):
        evaluate(small, covariance=np.zeros((2, 2)))


def test_joint_zero_count_refuses_unrepresentable_count_sensitivity() -> None:
    row = replace(observation(deposition=(1e308, 1e-16)), counts=np.array([0, 1]))
    with pytest.raises(ValidationError, match="count derivative is not representable"):
        evaluate(row, covariance=np.zeros((2, 2)))


@pytest.mark.parametrize(
    "field", ["ppe", "ppe_covariance", "counts", "deposition", "taxon_measured"]
)
@pytest.mark.parametrize("unresolved", [True, False])
def test_fixed_site_masks_cannot_become_backing_counts_parameters_or_covariance(
    field: str, unresolved: bool
) -> None:
    item = observation()
    ppe = np.array([1.4, 2.3])
    covariance = np.array([[0.01, 0.005], [0.005, 0.04]])

    def calculate() -> JointFixedSiteCovariance:
        return joint_fixed_site_covariance(
            (item,),
            parameter_ids=item.parameter_ids,
            ppe=ppe,
            ppe_covariance=covariance,
            assume_disjoint_window_count_independence=True,
            assume_distinct_unit_count_independence=True,
        )

    expected = calculate()
    value = (
        ppe
        if field == "ppe"
        else covariance
        if field == "ppe_covariance"
        else getattr(item, field)
    )
    mask = np.zeros(value.shape, dtype=bool)
    mask.flat[0] = unresolved
    masked = np.ma.array(value, mask=mask)
    if field == "ppe":
        ppe = masked
    elif field == "ppe_covariance":
        covariance = masked
    else:
        if field == "counts":
            item = replace(item, counts=masked)
        elif field == "deposition":
            item = replace(item, deposition=masked)
        else:
            item = replace(item, taxon_measured=masked)
    if unresolved:
        with pytest.raises(ValidationError, match=field + " contains masked"):
            calculate()
    else:
        actual = calculate()
        for name in (
            "cover",
            "count_jacobian",
            "ppe_jacobian",
            "counting_covariance",
            "ppe_covariance",
            "total_covariance",
        ):
            np.testing.assert_array_equal(
                getattr(actual, name), getattr(expected, name)
            )


def test_identical_geometry_is_one_count_observation_and_zero_contrast() -> None:
    out = evaluate(observation(), observation("b"))
    assert out.distinct_count_supports == 1
    assert out.count_jacobian.shape == (4, 2)
    assert out.counting_covariance[0, 0] == pytest.approx(0.0021)
    assert out.ppe_covariance[0, 0] == pytest.approx(0.002205)
    np.testing.assert_allclose(
        out.total_covariance[:2, 2:], out.total_covariance[:2, :2]
    )
    contrast = np.concatenate([np.eye(2), -np.eye(2)], axis=1)
    np.testing.assert_allclose(
        contrast @ out.total_covariance @ contrast.T, 0, atol=1e-15
    )


def test_count_and_ppe_derivatives_match_independent_perturbation() -> None:
    item = observation(deposition=(2.0, 0.7))
    p = np.array([1.4, 2.3])
    out = evaluate(item, ppe=p)
    n = item.counts.astype(float)

    def closed(
        count: NDArray[np.float64], parameters: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        weights = count / (item.deposition * parameters)
        return cast(NDArray[np.float64], weights / weights.sum())

    delta = 1e-5
    for column in range(2):
        perturbation = np.eye(2)[column] * delta
        dn = (closed(n + perturbation, p) - closed(n - perturbation, p)) / (2 * delta)
        dp = (closed(n, p + perturbation) - closed(n, p - perturbation)) / (2 * delta)
        np.testing.assert_allclose(
            out.count_jacobian[:, column], dn, rtol=2e-8, atol=1e-11
        )
        np.testing.assert_allclose(
            out.ppe_jacobian[:, column], dp, rtol=2e-8, atol=1e-11
        )
    np.testing.assert_allclose(np.ones(2) @ out.count_jacobian, 0, atol=1e-15)
    np.testing.assert_allclose(np.ones(2) @ out.ppe_jacobian, 0, atol=1e-15)


def test_disjoint_windows_share_ppe_but_not_declared_count_latents() -> None:
    a = observation()
    b = observation(
        "b",
        support=replace(
            a.support, younger_cal_bp=100, older_cal_bp=350, source_sha256="b" * 64
        ),
    )
    out = evaluate(a, b)
    assert out.distinct_count_supports == 2
    np.testing.assert_allclose(out.counting_covariance[:2, 2:], 0)
    np.testing.assert_allclose(out.ppe_covariance[:2, 2:], out.ppe_covariance[:2, :2])
    with pytest.raises(ValidationError, match="independence"):
        evaluate(a, b, windows=False)


def test_distinct_unit_count_independence_is_explicit() -> None:
    a = observation()
    b = observation(
        "b",
        support=replace(
            a.support,
            collection_unit_id=14989,
            dataset_id=20034,
            chronology_id=11601,
            source_sha256="b" * 64,
        ),
    )
    with pytest.raises(ValidationError, match="independence"):
        evaluate(a, b, units=False)
    out = evaluate(a, b)
    np.testing.assert_allclose(out.counting_covariance[:2, 2:], 0)
    assert out.ppe_covariance[0, 2] > 0


def test_one_native_dataset_cannot_supply_two_independent_collection_units() -> None:
    first = observation()
    second = observation(
        "b",
        support=replace(
            first.support, collection_unit_id=14989, source_sha256="b" * 64
        ),
    )
    for rows in ((first, second), (second, first)):
        with pytest.raises(ValidationError, match="conflicting collection units"):
            evaluate(*rows, units=True)


def test_asymmetric_geometry_and_global_parameter_permutation() -> None:
    rows = (observation(), observation("b", deposition=(2.0, 0.7)))
    out = evaluate(*rows)
    reordered = evaluate(
        *rows,
        parameters=("parameter-row/Pinus", "parameter-row/Betula"),
        covariance=np.diag([0.04, 0.01]),
    )
    np.testing.assert_allclose(
        out.total_covariance, reordered.total_covariance, atol=1e-15
    )
    assert np.linalg.eigvalsh(out.total_covariance).min() > -1e-15
    for section in out.result_slices:
        closure = np.zeros(4)
        closure[section] = 1
        np.testing.assert_allclose(closure @ out.total_covariance, 0, atol=1e-15)
    assert not out.total_covariance.flags.writeable


@pytest.mark.parametrize(
    "mutation",
    [
        "counts",
        "panel",
        "overlap",
        "chronology",
        "dataset",
        "digest",
        "mask",
        "fractional",
        "unknown_parameter",
        "nonpositive_k",
    ],
)
def test_unresolved_support_or_invalid_source_axes_refuse(mutation: str) -> None:
    a = observation()
    b = observation("b")
    if mutation == "counts":
        b = replace(b, counts=np.array([31, 69]))
    elif mutation == "panel":
        b = replace(b, parameter_ids=tuple(reversed(b.parameter_ids)))
    elif mutation == "overlap":
        b = replace(
            b, support=replace(b.support, older_cal_bp=120, source_sha256="b" * 64)
        )
    elif mutation == "chronology":
        b = replace(
            b, support=replace(b.support, chronology_id=37159, source_sha256="b" * 64)
        )
    elif mutation == "dataset":
        b = replace(
            b, support=replace(b.support, dataset_id=1234, source_sha256="b" * 64)
        )
    elif mutation == "digest":
        b = replace(b, support=replace(b.support, collection_unit_id=14989))
    elif mutation == "mask":
        b = replace(b, taxon_measured=np.array([True, False]))
    elif mutation == "fractional":
        b = replace(b, counts=np.array([30.5, 70]))
    elif mutation == "unknown_parameter":
        b = replace(b, parameter_ids=("unknown", b.parameter_ids[1]))
    elif mutation == "nonpositive_k":
        b = replace(b, deposition=np.array([0, 1]))
    with pytest.raises(ValidationError):
        evaluate(a, b)


@pytest.mark.parametrize(
    "covariance",
    [
        np.array([[0, 1e-20], [1e-20, 0]]),
        np.array([[1, 2], [2, 1]]),
        np.array([[1, 0], [0.1, 1]]),
    ],
)
def test_invalid_global_ppe_covariance_refuses(
    covariance: NDArray[Any],
) -> None:
    with pytest.raises(ValidationError):
        evaluate(observation(), covariance=covariance)


def test_pair_symmetry_check_refuses_underflowing_ratio_under_strict_caller() -> None:
    from bijux_pollenomics_lra.reconstruction.covariance_precision import (
        PropagatedBlock,
        validate_block,
    )

    smallest = np.nextafter(0.0, 1.0)
    matrix = np.array([[1.0, smallest], [1e308, 1.0]])
    with (
        np.errstate(under="raise"),
        pytest.raises(ValidationError, match="symmetric"),
    ):
        validate_block(
            PropagatedBlock(matrix, np.zeros_like(matrix), np.zeros_like(matrix))
        )
