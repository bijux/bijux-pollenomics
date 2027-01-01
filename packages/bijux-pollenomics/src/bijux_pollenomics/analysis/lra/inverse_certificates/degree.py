"""Closed-form degree certificates for specified polynomial maps."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class DegreeCertificate:
    """The degree and distinct root count within the declared open square."""

    degree: int
    roots: int


def polynomial_degree(
    family: Literal["cubic", "quadratic"], offset: Fraction = Fraction(0)
) -> DegreeCertificate:
    """Certify F(x,y)=0 on (-2,2)² for one of two explicit map families.

    Cubic: (x³−x,y), offset must be zero. Quadratic: (x²−offset,y).
    Boundary roots are refused, not counted as interior.
    """
    if not isinstance(offset, Fraction):
        raise ValueError("offset must be an exact fraction")
    if family == "cubic":
        if offset:
            raise ValueError("cubic family does not accept an offset")
        return DegreeCertificate(1, 3)
    if family != "quadratic":
        raise ValueError("unknown polynomial family")
    if offset == 4:
        raise ValueError("zero touches the square boundary")
    if offset == 0:
        return DegreeCertificate(0, 1)
    if 0 < offset < 4:
        return DegreeCertificate(0, 2)
    return DegreeCertificate(0, 0)
