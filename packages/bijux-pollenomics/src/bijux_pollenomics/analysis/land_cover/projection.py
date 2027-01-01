"""Preserve signed, clipped and reclosed cover as distinct layers."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Layers:
    """One signed vector, its nonnegative clipping and closed projection."""

    signed: tuple[Fraction, ...]
    clipped: tuple[Fraction, ...]
    reclosed: tuple[Fraction, ...]


def project(values: tuple[Fraction, ...]) -> Layers:
    """Clip and reclose a signed vector, refusing zero projected support."""
    if not values or any(type(x) is not Fraction for x in values):
        raise ValueError("a nonempty exact signed vector is required")
    clipped = tuple(max(Fraction(), x) for x in values)
    total = sum(clipped, Fraction())
    if not total:
        raise ValueError("zero projected total cannot be reclosed")
    return Layers(values, clipped, tuple(x / total for x in clipped))
