"""Compare finite front models under common bounded receiver errors."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True)
class Front:
    """A cover front, baseline and amplitude at one declared epoch."""

    identity: str
    position: Fraction
    baseline: Fraction
    amplitude: Fraction


def ambiguous_front_pairs(
    latitudes: tuple[Fraction, ...],
    receivers: tuple[tuple[Fraction, ...], ...],
    models: tuple[Front, ...],
    error: Fraction,
) -> tuple[tuple[str, str], ...]:
    """Return all distinct-front model pairs with overlapping error boxes."""
    if (
        not latitudes
        or len(set(latitudes)) != len(latitudes)
        or any(not isinstance(x, Fraction) for x in latitudes)
    ):
        raise ValueError("Distinct exact latitude coordinates are required")
    if not receivers or any(
        len(row) != len(latitudes)
        or any(not isinstance(v, Fraction) or v < 0 for v in row)
        or sum(row) != 1
        for row in receivers
    ):
        raise ValueError("Each receiver needs nonnegative exact unit weights")
    if (
        not isinstance(error, Fraction)
        or error < 0
        or not models
        or len({m.identity for m in models}) != len(models)
    ):
        raise ValueError(
            "Models need distinct identities and a nonnegative exact error bound"
        )
    if any(
        not m.identity
        or any(
            not isinstance(v, Fraction) for v in (m.position, m.baseline, m.amplitude)
        )
        or m.baseline < 0
        or m.amplitude < 0
        or m.baseline + m.amplitude > 1
        for m in models
    ):
        raise ValueError("Front parameters must define unit-bounded cover")

    def prediction(model: Front) -> tuple[Fraction, ...]:
        cover = tuple(
            model.baseline + (model.amplitude if latitude <= model.position else 0)
            for latitude in latitudes
        )
        return tuple(
            sum((w * x for w, x in zip(row, cover, strict=True)), Fraction())
            for row in receivers
        )

    return tuple(
        (a.identity, b.identity)
        for a, b in combinations(models, 2)
        if a.position != b.position
        and all(
            abs(x - y) <= 2 * error
            for x, y in zip(prediction(a), prediction(b), strict=True)
        )
    )


def minimum_detectable_displacement(
    latitudes: tuple[Fraction, ...],
    receivers: tuple[tuple[Fraction, ...], ...],
    models: tuple[Front, ...],
    error: Fraction,
) -> Fraction | None:
    """Find the least nonvacuous finite displacement uniformly separated by data."""
    ambiguous = set(ambiguous_front_pairs(latitudes, receivers, models, error))
    pairs = tuple(
        (a, b, abs(a.position - b.position))
        for a, b in combinations(models, 2)
        if a.position != b.position
    )
    for threshold in sorted({distance for _, _, distance in pairs}):
        if all(
            (a.identity, b.identity) not in ambiguous
            for a, b, distance in pairs
            if distance >= threshold
        ):
            return threshold
    return None
