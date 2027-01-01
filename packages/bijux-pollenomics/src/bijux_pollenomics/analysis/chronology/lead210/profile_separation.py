"""Finite lead-210 transport profile sets with joint nuisance variation."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from bijux_pollenomics.analysis.chronology.sediment_transport import profile


@dataclass(frozen=True)
class Model:
    """Admitted piecewise velocities, mixing interfaces and surface supply."""

    velocities: tuple[Fraction, ...]
    diffusivity: Fraction
    mixing_edges: int
    surface: Fraction


@dataclass(frozen=True)
class Separation:
    """Closest pair and global squared distance for two finite rate families."""

    rate_a: Fraction
    rate_b: Fraction
    squared_distance: Fraction
    model_a: Model
    model_b: Model
    distinguishable: bool


def _predictions(
    models: tuple[Model, ...], decay: Fraction, cells: tuple[int, ...]
) -> tuple[tuple[Fraction, ...], ...]:
    if not models or not cells or len(set(cells)) != len(cells):
        raise ValueError("a finite nonempty family and observation design are required")
    n = len(models[0].velocities)
    if (
        any(type(i) is not int or not 0 <= i < n for i in cells)
        or any(len(model.velocities) != n for model in models)
        or any(model.velocities[:-1] != models[0].velocities[:-1] for model in models)
    ):
        raise ValueError("rate families need a common fixed prefix and valid cells")
    return tuple(
        tuple(values[i] for i in cells)
        for values in (
            profile(
                model.velocities,
                model.diffusivity,
                model.mixing_edges,
                decay,
                model.surface,
            )
            for model in models
        )
    )


def _distance(a: tuple[Fraction, ...], b: tuple[Fraction, ...]) -> Fraction:
    return sum(((x - y) ** 2 for x, y in zip(a, b, strict=True)), Fraction(0))


def rate_separations(
    models: tuple[Model, ...],
    decay: Fraction,
    cells: tuple[int, ...],
    squared_error_limit: Fraction,
) -> tuple[Separation, ...]:
    """Compare all rate pairs, independently varying all admitted nuisance states.

    Independent Euclidean error balls of squared radius ``squared_error_limit``
    overlap iff squared distance is at most four times that value. Rate is the
    final interval's velocity; earlier interval velocities are held fixed.
    """
    if not isinstance(squared_error_limit, Fraction) or squared_error_limit < 0:
        raise ValueError("error bound must be a nonnegative rational")
    values = _predictions(models, decay, cells)
    rates = sorted({model.velocities[-1] for model in models})
    results = []
    for a, b in combinations(rates, 2):
        pairs = (
            (_distance(values[i], values[j]), i, j)
            for i, model_a in enumerate(models)
            for j, model_b in enumerate(models)
            if model_a.velocities[-1] == a and model_b.velocities[-1] == b
        )
        distance, i, j = min(pairs)
        results.append(
            Separation(
                a, b, distance, models[i], models[j], distance > 4 * squared_error_limit
            )
        )
    return tuple(results)


def compatible_models(
    models: tuple[Model, ...],
    decay: Fraction,
    cells: tuple[int, ...],
    observations: tuple[Fraction, ...] | None,
    squared_error_limit: Fraction,
) -> tuple[Model, ...] | None:
    """Return feasible finite models; None means that no profile was supplied."""
    if not isinstance(squared_error_limit, Fraction) or squared_error_limit < 0:
        raise ValueError("error bound must be a nonnegative rational")
    predictions = _predictions(models, decay, cells)
    if observations is None:
        return None
    if len(observations) != len(cells) or any(
        not isinstance(x, Fraction) for x in observations
    ):
        raise ValueError("observations must match the sampled cells")
    return tuple(
        model
        for model, values in zip(models, predictions, strict=True)
        if _distance(values, observations) <= squared_error_limit
    )


def minimum_distinguishable_contrast(
    separations: tuple[Separation, ...],
) -> Fraction | None:
    """Return the smallest separated rate contrast in the enumerated family.

    This is not a universal threshold: finite families can have overlapping
    models at larger contrasts, and absent rate pairs have not been evaluated.
    """
    contrasts = [
        item.rate_b - item.rate_a for item in separations if item.distinguishable
    ]
    return min(contrasts) if contrasts else None
