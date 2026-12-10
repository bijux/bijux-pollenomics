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
