"""Keep signed, clipped and reclosed values in distinct representations."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Projection:
    """Three distinct layers of one complete declared component vector."""

    signed: tuple[Fraction, ...]
    clipped: tuple[Fraction, ...]
    reclosed: tuple[Fraction, ...]


def project(values: tuple[Fraction, ...]) -> Projection:
    """Clip negative inputs then reclose, retaining the original signed values.

    This numerical transformation does not establish physical admissibility.
    Component identity and matched axis ordering remain the caller's duty.
    """
    if (
        not isinstance(values, tuple)
        or not values
        or any(type(v) is not Fraction for v in values)
    ):
        raise ValueError("a retained nonempty exact component vector is required")
    clipped = tuple(max(Fraction(), value) for value in values)
    total = sum(clipped, Fraction())
    if total == 0:
        raise ValueError("cannot reclose zero total")
    return Projection(values, clipped, tuple(value / total for value in clipped))
