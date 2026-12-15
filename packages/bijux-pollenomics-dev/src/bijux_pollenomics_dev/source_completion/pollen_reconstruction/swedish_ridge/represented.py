"""Encode an exact rational certificate for a represented ridge system."""

from __future__ import annotations

from fractions import Fraction
from math import lcm
from typing import Any

import numpy as np


def exact_float(value: Any) -> Fraction:
    """Interpret a binary64 value as its exact rational number."""
    return Fraction.from_float(float(value))


def encode_system(
    design: np.ndarray, response: np.ndarray, coefficients: np.ndarray, penalty: float
) -> tuple[list[dict[str, int]], Fraction, int]:
    """Encode each supported ridge axis and return its largest residual bound."""
    if (
        design.shape != (2, 2)
        or response.ndim != 2
        or response.shape != coefficients.shape
        or response.shape[0] != 2
        or response.shape[1] == 0
    ):
        raise ValueError("Represented ridge axes differ")
    ridge = exact_float(penalty)
    matrix = [
        [
            sum(
                (
                    exact_float(design[k, i]) * exact_float(design[k, j])
                    for k in range(2)
                ),
                Fraction(),
            )
            + (ridge if i == j else 0)
            for j in range(2)
        ]
        for i in range(2)
    ]
    coupling = -matrix[0][1]
    if (
        ridge <= 0
        or coupling < 0
        or matrix[1][0] != matrix[0][1]
        or matrix[0][0] != ridge + coupling
        or matrix[1][1] != ridge + coupling
    ):
        raise ValueError("Represented ridge matrix is not the supported symmetric form")
    determinant = matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]
    if determinant <= 0:
        raise ValueError("Represented ridge matrix is not positive definite")
    matrix_scale = lcm(ridge.denominator, coupling.denominator)
    margin = int(ridge * matrix_scale)
    cross = int(coupling * matrix_scale)
    claims: list[dict[str, int]] = []
    bounds: list[Fraction] = []
    for taxon in range(response.shape[1]):
        rhs = [
            sum(
                (
                    exact_float(design[k, i]) * exact_float(response[k, taxon])
                    for k in range(2)
                ),
                Fraction(),
            )
            for i in range(2)
        ]
        beta = [exact_float(coefficients[i, taxon]) for i in range(2)]
        solution = [
            (rhs[0] * matrix[1][1] - matrix[0][1] * rhs[1]) / determinant,
            (matrix[0][0] * rhs[1] - matrix[1][0] * rhs[0]) / determinant,
        ]
        scale = lcm(*(v.denominator for v in (*rhs, *beta, *solution)))
        encoded_rhs = [value * matrix_scale * scale for value in rhs]
        if any(value.denominator != 1 for value in encoded_rhs):
            raise ValueError("Cannot encode the exact ridge system")
        right = [int(value) for value in encoded_rhs]
        observed = [int(value * scale) for value in beta]
        exact = [int(value * scale) for value in solution]
        residual = [
            right[i] - ((margin + cross) * observed[i] - cross * observed[1 - i])
            for i in range(2)
        ]
        maximum = max(map(abs, residual))
        bounds.append(Fraction(maximum, margin * scale))
        claims.append(
            {
                "margin": margin,
                "coupling": cross,
                "scale": scale,
                "beta0": observed[0],
                "beta1": observed[1],
                "solution0": exact[0],
                "solution1": exact[1],
                "rhs0": right[0],
                "rhs1": right[1],
                "maximum": maximum,
            }
        )
    return claims, max(bounds), matrix_scale
