"""Finite steady one-dimensional tracer transport with variable mixing depth."""

from __future__ import annotations

from fractions import Fraction


def profile(
    velocities: tuple[Fraction, ...],
    diffusivity: Fraction,
    mixing_edges: int,
    decay: Fraction,
    surface: Fraction,
    bottom: Fraction = Fraction(0),
) -> tuple[Fraction, ...]:
    """Solve a unit-grid upwind advection–diffusion balance exactly.

    Each cell has a positive downward outgoing interface velocity and nonnegative decay. The
    first ``mixing_edges`` of the N+1 cell interfaces have common diffusivity;
    the others have none. Surface and bottom are fixed concentrations.
    This is a specified discretized model, not a qualified natural core.
    """
    n = len(velocities)
    if (
        not n
        or any(not isinstance(v, Fraction) or v <= 0 for v in velocities)
        or not isinstance(diffusivity, Fraction)
        or diffusivity < 0
        or type(mixing_edges) is not int
        or not 0 <= mixing_edges <= n + 1
        or not isinstance(decay, Fraction)
        or decay < 0
        or not isinstance(surface, Fraction)
        or not isinstance(bottom, Fraction)
        or surface < 0
        or bottom < 0
    ):
        raise ValueError("invalid finite transport parameters")
    augmented = [[Fraction(0) for _ in range(n + 1)] for _ in range(n)]
    for i, velocity in enumerate(velocities):
        left = diffusivity if i < mixing_edges else Fraction(0)
        right = diffusivity if i + 1 < mixing_edges else Fraction(0)
        diagonal = velocity + left + right + decay
        augmented[i][i] = diagonal
        if i:
            augmented[i][i - 1] = -(velocities[i - 1] + left)
        else:
            augmented[i][-1] += (velocity + left) * surface
        if i + 1 < n:
            augmented[i][i + 1] = -right
        else:
            augmented[i][-1] += right * bottom
    # Exact elimination is valid here: positive advection and nonnegative
    # diffusion/decay give a nonsingular transport matrix.
    for k in range(n):
        pivot = augmented[k][k]
        if not pivot:
            raise ValueError("singular transport system")
        for i in range(k + 1, n):
            ratio = augmented[i][k] / pivot
            for j in range(k, n + 1):
                augmented[i][j] -= ratio * augmented[k][j]
    values = [Fraction(0)] * n
    for i in range(n - 1, -1, -1):
        values[i] = (
            augmented[i][-1]
            - sum((augmented[i][j] * values[j] for j in range(i + 1, n)), Fraction(0))
        ) / augmented[i][i]
    return tuple(values)


def compatible_depths(
    velocities: tuple[Fraction, ...],
    diffusivity: Fraction,
    depths: tuple[int, ...],
    decay: Fraction,
    surface: Fraction,
    observation_cells: tuple[int, ...],
    observations: tuple[Fraction, ...],
    squared_error_limit: Fraction,
) -> tuple[int, ...]:
    """List every supplied mixing depth within an L2 error ball.

    Cell indices are zero-based. The result is global only over the supplied
    finite depth set and fixed nuisance values; a single member is identified
    at the specified noise bound only within that family.
    """
    if (
        not depths
        or len(set(depths)) != len(depths)
        or not observation_cells
        or len(set(observation_cells)) != len(observation_cells)
        or len(observation_cells) != len(observations)
        or any(
            type(i) is not int or not 0 <= i < len(velocities)
            for i in observation_cells
        )
        or any(not isinstance(value, Fraction) for value in observations)
        or not isinstance(squared_error_limit, Fraction)
        or squared_error_limit < 0
    ):
        raise ValueError("invalid finite observation design")
    result = []
    for depth in depths:
        prediction = profile(velocities, diffusivity, depth, decay, surface)
        distance = sum(
            (
                (prediction[cell] - value) ** 2
                for cell, value in zip(observation_cells, observations, strict=True)
            ),
            Fraction(0),
        )
        if distance <= squared_error_limit:
            result.append(depth)
    return tuple(result)
