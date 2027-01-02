"""Exact finite-metric cover envelopes under a declared regularity bound."""

from fractions import Fraction

Interval = tuple[Fraction, Fraction]


def finite_envelopes(
    distances: tuple[tuple[Fraction, ...], ...],
    observations: tuple[tuple[int, Fraction, Fraction], ...],
    constant: Fraction,
) -> tuple[Interval, ...]:
    """Return pointwise sharp cover envelopes or refuse inconsistent inputs."""
    if (
        not isinstance(distances, tuple)
        or not distances
        or any(
            not isinstance(row, tuple) or len(row) != len(distances)
            for row in distances
        )
        or any(type(x) is not Fraction or x < 0 for row in distances for x in row)
        or type(constant) is not Fraction
        or constant < 0
        or not isinstance(observations, tuple)
        or not observations
    ):
        raise ValueError(
            "a finite exact metric, observations and nonnegative bound are required"
        )
    count = len(distances)
    if any(
        distances[i][j] != distances[j][i]
        or (distances[i][j] == 0) != (i == j)
        or any(
            distances[i][j] > distances[i][k] + distances[k][j] for k in range(count)
        )
        for i in range(count)
        for j in range(count)
    ):
        raise ValueError("distance matrix must be a metric")
    for row in observations:
        if (
            not isinstance(row, tuple)
            or len(row) != 3
            or type(row[0]) is not int
            or not 0 <= row[0] < count
            or type(row[1]) is not Fraction
            or type(row[2]) is not Fraction
            or not 0 <= row[1] <= row[2] <= 1
        ):
            raise ValueError("observation identity and unit-interval bounds required")
    result = tuple(
        (
            max(
                Fraction(0),
                *(lo - constant * distances[i][j] for j, lo, _ in observations),
            ),
            min(
                Fraction(1),
                *(hi + constant * distances[i][j] for j, _, hi in observations),
            ),
        )
        for i in range(count)
    )
    if any(lo > hi for lo, hi in result):
        raise ValueError("observation constraints are incompatible with the bound")
    return result


def area_enclosure(
    envelopes: tuple[Interval, ...], areas: tuple[Fraction, ...]
) -> Interval:
    """Aggregate interval fields on a fixed finite mask.

    Sharpness requires jointly feasible endpoint fields, as returned by
    ``finite_envelopes`` for its declared metric and observations.
    """
    if (
        not isinstance(envelopes, tuple)
        or not isinstance(areas, tuple)
        or not areas
        or len(envelopes) != len(areas)
        or any(type(area) is not Fraction or area < 0 for area in areas)
        or sum(areas, Fraction()) <= 0
        or any(
            not isinstance(row, tuple)
            or len(row) != 2
            or any(type(x) is not Fraction for x in row)
            or not 0 <= row[0] <= row[1] <= 1
            for row in envelopes
        )
    ):
        raise ValueError("matching exact area and unit-interval envelopes required")
    total = sum(areas, Fraction())
    return (
        sum(
            (area * bounds[0] for area, bounds in zip(areas, envelopes, strict=True)),
            Fraction(),
        )
        / total,
        sum(
            (area * bounds[1] for area, bounds in zip(areas, envelopes, strict=True)),
            Fraction(),
        )
        / total,
    )
