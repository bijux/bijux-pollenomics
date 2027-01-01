"""Exact two-taxon controls for pooled inverse-to-forward prediction."""

from fractions import Fraction

Vector = tuple[Fraction, Fraction]


def close(values: Vector) -> Vector:
    """Normalize a nonnegative pair with a positive total."""
    if len(values) != 2 or any(not isinstance(x, Fraction) or x < 0 for x in values):
        raise ValueError("two nonnegative exact values are required")
    total = sum(values, Fraction(0))
    if total == 0:
        raise ValueError("zero total cannot be closed")
    return values[0] / total, values[1] / total


def _responses(values: Vector) -> None:
    if len(values) != 2 or any(not isinstance(x, Fraction) or x <= 0 for x in values):
        raise ValueError("two strictly positive exact responses are required")


def inverse(counts: Vector, response: Vector) -> Vector:
    """Close response-corrected counts on their declared common axis."""
    _responses(response)
    counts = close(counts)
    return close((counts[0] / response[0], counts[1] / response[1]))


def forward(cover: Vector, response: Vector) -> Vector:
    """Close the pollen response of a cover vector on the same axis."""
    _responses(response)
    cover = close(cover)
    return close((cover[0] * response[0], cover[1] * response[1]))


def pooled_forward(counts: tuple[Vector, ...], response: Vector) -> Vector:
    """Average separately closed source inversions, then forward once."""
    if not counts:
        raise ValueError("at least one source place is required")
    covers = tuple(inverse(source, response) for source in counts)
    n = len(covers)
    return forward(
        (
            sum((x[0] for x in covers), Fraction()) / n,
            sum((x[1] for x in covers), Fraction()) / n,
        ),
        response,
    )
