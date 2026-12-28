"""Check the retained two-taxon Krageholm delta covariance against exact inputs."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from bijux_pollenomics_lra import api

Pair = tuple[Fraction, Fraction]
Matrix = tuple[Pair, Pair]
# For the retained two-axis, ordinary-scale case. The scale of a contraction
# includes the terms before multinomial subtraction and before paired
# differences. A local allowance of gamma(64) covers the binary64 depth of
# this path, including quotient formation and the two contrast operations.
_UNIT = Fraction(1, 2**53)
_ROUNDOFF = 64 * _UNIT / (1 - 64 * _UNIT)


class ExactRow(NamedTuple):
    """Exact Betula cover and loadings, with Poaceae the opposite derivative."""

    support: api.CountSupport
    counts: tuple[int, int]
    cover: Fraction
    counting: Pair
    ppe: Pair


@dataclass
class Comparison:
    """Track an exact comparison and its component-local arithmetic scale."""

    cells: int = 0
    max_error: Fraction = Fraction()
    max_allowance: Fraction = Fraction()

    def compare(
        self, actual: float, reference: Fraction, scale: Fraction, quantity: str
    ) -> None:
        """Refuse an incorrect value even when an unrelated component is large."""
        if not math.isfinite(actual):
            raise ValueError(f"{quantity} is not finite")
        error = abs(Fraction.from_float(actual) - reference)
        allowance = _ROUNDOFF * scale
        if error > allowance:
            raise ValueError(f"{quantity} differs from the exact represented inputs")
        self.cells += 1
        self.max_error = max(self.max_error, error)
        self.max_allowance = max(self.max_allowance, allowance)

    def receipt(self) -> dict[str, int | float]:
        """Return the size of the checked domain and its largest exact errors."""
        return {
            "cells": self.cells,
            "maximum_absolute_error": float(self.max_error),
            "maximum_component_allowance": float(self.max_allowance),
        }


def _row(source: api.ConditionalResultInput, ppe: Pair) -> ExactRow:
    """Differentiate the scalar quotient directly over exact binary64 inputs."""
    a, b = (int(value) for value in source.counts)
    k1, k2 = (Fraction.from_float(float(value)) for value in source.deposition)
    u, v = 1 / (k1 * ppe[0]), 1 / (k2 * ppe[1])
    denominator = a * u + b * v
    cover = a * u / denominator
    complement = b * v / denominator
    common_ppe_slope = cover * complement
    return ExactRow(
        source.support,
        (a, b),
        cover,
        (complement * u / denominator, -cover * v / denominator),
        (-common_ppe_slope / ppe[0], common_ppe_slope / ppe[1]),
    )


def _components(
    left: ExactRow, right: ExactRow, covariance: Matrix
) -> tuple[Pair, Pair]:
    """Return exact count/PPE terms and nonnegative pre-cancellation scales."""
    counting = count_scale = Fraction()
    if left.support == right.support:
        if left.counts != right.counts:
            raise ValueError("A repeated native support has different counts")
        a, b = left.counts
        total = a + b
        counting = (
            Fraction(a * b, total)
            * (left.counting[0] - left.counting[1])
            * (right.counting[0] - right.counting[1])
        )
        count_scale = sum(
            (
                abs(left.counting[i] * right.counting[j])
                * (
                    Fraction(left.counts[i] * left.counts[j], total)
                    + (left.counts[i] if i == j else 0)
                )
                for i in range(2)
                for j in range(2)
            ),
            start=Fraction(),
        )
    ppe_terms = tuple(
        left.ppe[i] * right.ppe[j] * covariance[i][j]
        for i in range(2)
        for j in range(2)
    )
    return (counting, sum(ppe_terms, start=Fraction())), (
        count_scale,
        sum(map(abs, ppe_terms), start=Fraction()),
    )


def _difference(reference: ExactRow, alternative: ExactRow) -> ExactRow:
    if (
        reference.support != alternative.support
        or reference.counts != alternative.counts
    ):
        raise ValueError("A paired contrast does not reuse the same native counts")
    return ExactRow(
        reference.support,
        reference.counts,
        alternative.cover - reference.cover,
        (
            alternative.counting[0] - reference.counting[0],
            alternative.counting[1] - reference.counting[1],
        ),
        (
            alternative.ppe[0] - reference.ppe[0],
            alternative.ppe[1] - reference.ppe[1],
        ),
    )


def _check_covariance(
    ledger: dict[str, Comparison],
    outputs: tuple[NDArray[np.float64], ...],
    left: ExactRow,
    right: ExactRow,
    value_scale: Pair,
    ppe_covariance: Matrix,
    left_offset: int,
    right_offset: int,
) -> None:
    values, _ = _components(left, right, ppe_covariance)
    for name, result, exact, bound in zip(
        ("counting", "ppe", "total"),
        outputs,
        (*values, values[0] + values[1]),
        (*value_scale, value_scale[0] + value_scale[1]),
        strict=True,
    ):
        for i in range(2):
            for j in range(2):
                ledger[name].compare(
                    float(result[left_offset + i, right_offset + j]),
                    exact if i == j else -exact,
                    bound,
                    name,
                )


def verify_source_arithmetic(
    requests: tuple[api.ConditionalResultInput, ...],
    ppe_values: NDArray[np.float64],
    ppe_covariance: NDArray[np.float64],
    joint: api.JointFixedSiteCovariance,
    contrast: NDArray[np.float64],
) -> dict[str, dict[str, int | float]]:
    """Compare marginal, joint, and signed paired output to an exact oracle."""
    if (
        ppe_values.shape != (2,)
        or ppe_covariance.shape != (2, 2)
        or tuple(row.result_id for row in requests) != joint.result_ids
        or any(tuple(row.parameter_ids) != joint.parameter_ids for row in requests)
        or len(requests) % 2 != 0
        or not requests
    ):
        raise ValueError("Krageholm two-taxon result, count or PPE axes differ")
    ppe = (
        Fraction.from_float(float(ppe_values[0])),
        Fraction.from_float(float(ppe_values[1])),
    )

    def covariance_row(index: int) -> Pair:
        return (
            Fraction.from_float(float(ppe_covariance[index, 0])),
            Fraction.from_float(float(ppe_covariance[index, 1])),
        )

    covariance = (covariance_row(0), covariance_row(1))
    # The retained analyst-declared KRAG law varies Betula alone.
    if covariance[0][0] <= 0 or any(
        entry != 0 for entry in (covariance[0][1], *covariance[1])
    ):
        raise ValueError("The retained Krageholm PPE covariance declaration differs")
    rows = tuple(_row(request, ppe) for request in requests)
    support_columns = {
        source: index
        for index, source in enumerate(dict.fromkeys(row.support for row in rows))
    }
    dimension = 2 * len(rows)
    if (
        joint.count_jacobian.shape != (dimension, 2 * len(support_columns))
        or joint.ppe_jacobian.shape != (dimension, 2)
        or contrast.shape != (len(rows), dimension)
        or len(joint.result_slices) != len(rows)
        or joint.cover.shape != (dimension,)
        or any(
            block.shape != (dimension, dimension)
            for block in (
                joint.counting_covariance,
                joint.ppe_covariance,
                joint.total_covariance,
            )
        )
        or joint.distinct_count_supports != len(support_columns)
    ):
        raise ValueError("Krageholm derivative or signed contrast dimensions differ")

    separate = ("counting", "ppe", "total")
    joint_check = {name: Comparison() for name in separate}
    marginal_check = {name: Comparison() for name in separate}
    contrast_check = {name: Comparison() for name in separate}
    cover_check = Comparison()
    count_derivative_check = Comparison()
    ppe_derivative_check = Comparison()
    contrast_cover_check = Comparison()
    joint_outputs = (
        joint.counting_covariance,
        joint.ppe_covariance,
        joint.total_covariance,
    )
    for i, row in enumerate(rows):
        section = joint.result_slices[i]
        if section != slice(2 * i, 2 * i + 2):
            raise ValueError("Krageholm result slice order differs")
        request = requests[i]
        marginal = api.fixed_site_cover_covariance(
            request.counts[None, :],
            request.deposition[None, :],
            ppe_values,
            ppe_covariance,
            taxon_measured=request.taxon_measured[None, :],
        )
        for offset, expected in enumerate((row.cover, 1 - row.cover)):
            cover_check.compare(
                float(joint.cover[2 * i + offset]), expected, expected, "joint cover"
            )
            cover_check.compare(
                float(marginal.cover[offset]), expected, expected, "marginal cover"
            )
            sign = 1 if offset == 0 else -1
            for source, column in support_columns.items():
                for taxon in range(2):
                    exact = (
                        sign * row.counting[taxon]
                        if source == row.support
                        else Fraction()
                    )
                    count_derivative_check.compare(
                        float(joint.count_jacobian[2 * i + offset, 2 * column + taxon]),
                        exact,
                        abs(exact),
                        "count Jacobian",
                    )
            for taxon in range(2):
                exact = sign * row.ppe[taxon]
                ppe_derivative_check.compare(
                    float(joint.ppe_jacobian[2 * i + offset, taxon]),
                    exact,
                    abs(exact),
                    "PPE Jacobian",
                )
        _check_covariance(
            marginal_check,
            (
                marginal.counting_covariance,
                marginal.ppe_covariance,
                marginal.total_covariance,
            ),
            row,
            row,
            _components(row, row, covariance)[1],
            covariance,
            0,
            0,
        )
        for j, other in enumerate(rows):
            _check_covariance(
                joint_check,
                joint_outputs,
                row,
                other,
                _components(row, other, covariance)[1],
                covariance,
                2 * i,
                2 * j,
            )

    paired = tuple(zip(rows[::2], rows[1::2], strict=True))
    differences = tuple(
        _difference(reference, alternate) for reference, alternate in paired
    )
    expected_contrast = np.zeros_like(contrast)
    for i in range(len(paired)):
        expected_contrast[2 * i : 2 * i + 2, 4 * i : 4 * i + 2] = -np.eye(2)
        expected_contrast[2 * i : 2 * i + 2, 4 * i + 2 : 4 * i + 4] = np.eye(2)
    if not np.array_equal(contrast, expected_contrast):
        raise ValueError("Krageholm signed contrast order or arithmetic differs")
    contrast_outputs = tuple(contrast @ out @ contrast.T for out in joint_outputs)
    actual_contrast_cover = contrast @ joint.cover
    for i, left in enumerate(differences):
        contrast_cover_check.compare(
            float(actual_contrast_cover[2 * i]),
            left.cover,
            sum((row.cover for row in paired[i]), start=Fraction()),
            "paired Betula cover",
        )
        contrast_cover_check.compare(
            float(actual_contrast_cover[2 * i + 1]),
            -left.cover,
            sum((1 - row.cover for row in paired[i]), start=Fraction()),
            "paired Poaceae cover",
        )
        for j, right in enumerate(differences):
            scales = tuple(
                _components(a, b, covariance)[1] for a in paired[i] for b in paired[j]
            )
            scale = (
                sum((pair[0] for pair in scales), start=Fraction()),
                sum((pair[1] for pair in scales), start=Fraction()),
            )
            _check_covariance(
                contrast_check,
                contrast_outputs,
                left,
                right,
                scale,
                covariance,
                2 * i,
                2 * j,
            )

    return {
        "marginal_and_joint_cover": cover_check.receipt(),
        "joint_count_jacobian": count_derivative_check.receipt(),
        "joint_ppe_jacobian": ppe_derivative_check.receipt(),
        "paired_cover": contrast_cover_check.receipt(),
        **{
            f"{scope}_{name}": comparison.receipt()
            for scope, ledger in (
                ("marginal", marginal_check),
                ("joint", joint_check),
                ("paired", contrast_check),
            )
            for name, comparison in ledger.items()
        },
    }
