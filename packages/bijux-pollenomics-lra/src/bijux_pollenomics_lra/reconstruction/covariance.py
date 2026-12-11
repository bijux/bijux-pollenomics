"""Exact sample covariance for represented binary64 draw matrices."""

from fractions import Fraction

import numpy as np


def exact_binary64_sample_covariance(selected: np.ndarray) -> np.ndarray:
    """Round exact sample covariance of retained binary64 inputs."""
    count, width = selected.shape
    columns = [
        tuple(Fraction.from_float(float(x)) for x in selected[:, i])
        for i in range(width)
    ]
    sums = [sum(column) for column in columns]
    matrix = np.empty((width, width), dtype=float)
    for i, left in enumerate(columns):
        for j in range(i, width):
            numerator = (
                count * sum(a * b for a, b in zip(left, columns[j], strict=True))
                - sums[i] * sums[j]
            )
            exact = numerator / (count * (count - 1))
            try:
                value = float(exact)
            except OverflowError:
                value = np.nan
            if exact and value == 0:
                value = np.nan
            matrix[i, j] = matrix[j, i] = value
    return matrix


def integer_binary64_sample_covariance(
    selected: np.ndarray, *, max_operand_bits: int
) -> np.ndarray | None:
    """Exactly accumulate represented binary64 values with bounded integers.

    Each column uses its own power-of-two denominator. Return None before
    constructing oversized integers if any aligned numerator exceeds the bound.
    Nonzero results lost to binary64 underflow remain unresolved (NaN).
    """
    count, width = selected.shape
    columns: list[list[int]] = []
    sums: list[int] = []
    exponents: list[int] = []
    for index in range(width):
        ratios = [float(value).as_integer_ratio() for value in selected[:, index]]
        exponent = max(denominator.bit_length() - 1 for _, denominator in ratios)
        if any(
            numerator != 0
            and numerator.bit_length() + exponent - (denominator.bit_length() - 1)
            > max_operand_bits
            for numerator, denominator in ratios
        ):
            return None
        column = [
            numerator << (exponent - (denominator.bit_length() - 1))
            for numerator, denominator in ratios
        ]
        columns.append(column)
        sums.append(sum(column))
        exponents.append(exponent)
    matrix = np.empty((width, width), dtype=float)
    for i, left in enumerate(columns):
        for j in range(i, width):
            numerator = (
                count * sum(a * b for a, b in zip(left, columns[j], strict=True))
                - sums[i] * sums[j]
            )
            exact = Fraction(
                numerator, count * (count - 1) * (1 << (exponents[i] + exponents[j]))
            )
            try:
                value = float(exact)
            except OverflowError:
                value = np.nan
            if exact and value == 0:
                value = np.nan
            matrix[i, j] = matrix[j, i] = value
    return matrix
