"""Exact normalized nonlinear response examples on a two-taxon simplex."""

from fractions import Fraction
from typing import Literal


def response(
    cereal: Fraction, mode: Literal["square", "fold"]
) -> tuple[Fraction, Fraction]:
    """Return normalized synthetic response for c and 1-c with unit PPE."""
    if type(cereal) is not Fraction or not 0 <= cereal <= 1:
        raise ValueError("cover must be an exact unit interval value")
    vegetation = (cereal, 1 - cereal)
    if mode == "square":
        values = tuple(x * x for x in vegetation)
    elif mode == "fold":
        values = tuple(x * (1 - x) for x in vegetation)
    else:
        raise ValueError("response mode is not supported")
    denominator = sum(values, Fraction())
    if denominator == 0:
        raise ValueError("zero total response is not a probability")
    return values[0] / denominator, values[1] / denominator


def linear_certificate(x: tuple[Fraction, Fraction]) -> tuple[Fraction, Fraction]:
    """Return <x,Mx> and ||x||² for M=[[2,1],[1,2]]."""
    if len(x) != 2 or any(type(v) is not Fraction for v in x):
        raise ValueError("two exact coordinates are required")
    a, b = x
    return 2 * a * a + 2 * a * b + 2 * b * b, a * a + b * b


def affine_inverse(
    pollen: tuple[Fraction, Fraction],
    productivity: tuple[Fraction, Fraction],
    offsets: tuple[Fraction, Fraction],
) -> tuple[Fraction, Fraction] | None:
    """Solve the common-normalizer equation for f_i(c_i)=c_i+offset_i.

    A valid observation can be impossible under an explicitly positive
    response floor. ``None`` represents that incompatibility, not absence of
    an ecological taxon or a valid fitted solution.
    """
    if (
        any(type(x) is not Fraction for x in (*pollen, *productivity, *offsets))
        or len(pollen) != 2
        or len(productivity) != 2
        or len(offsets) != 2
        or any(x < 0 for x in pollen)
        or sum(pollen, Fraction()) != 1
        or any(x <= 0 for x in productivity)
        or any(x < 0 for x in offsets)
    ):
        raise ValueError(
            "two valid probabilities and positive productivity are required"
        )
    denominator = sum(
        (p / rho for p, rho in zip(pollen, productivity, strict=True)), Fraction()
    )
    normalizer = (1 + sum(offsets, Fraction())) / denominator
    cover = tuple(
        normalizer * p / rho - offset
        for p, rho, offset in zip(pollen, productivity, offsets, strict=True)
    )
    if any(not 0 <= x <= 1 for x in cover):
        return None
    return cover[0], cover[1]
