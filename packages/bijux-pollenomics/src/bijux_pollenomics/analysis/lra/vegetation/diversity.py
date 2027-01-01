"""Finite synthetic vegetation-diversity controls under shared productivity."""

from fractions import Fraction
from math import log


def normalized_response(
    cover: tuple[Fraction, ...], productivity: tuple[Fraction, ...]
) -> tuple[Fraction, ...]:
    """Return normalized pollen for positive productivity and unit vegetation."""
    if (
        not cover
        or len(cover) != len(productivity)
        or any(type(c) is not Fraction or c < 0 for c in cover)
        or sum(cover, Fraction()) != 1
        or any(type(r) is not Fraction or r <= 0 for r in productivity)
    ):
        raise ValueError(
            "a unit cover and aligned positive exact productivity are required"
        )
    weighted = tuple(c * r for c, r in zip(cover, productivity, strict=True))
    total = sum(weighted, Fraction())
    return tuple(x / total for x in weighted)


def shannon(cover: tuple[Fraction, ...]) -> float:
    """Evaluate Shannon entropy in nats, using the 0 log 0 convention."""
    if (
        not cover
        or any(type(x) is not Fraction or x < 0 for x in cover)
        or sum(cover, Fraction()) != 1
    ):
        raise ValueError("a unit exact cover is required")
    return -sum(float(x) * (log(x.numerator) - log(x.denominator)) for x in cover if x)


def comparison_svg() -> str:
    """Render two possible covers for the same synthetic pollen share."""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="460" height="135" role="img" aria-label="Same pollen composition and different vegetation diversity">
<rect width="460" height="135" fill="white"/><text x="15" y="20">Pollen share (1/2, 1/2)</text><rect x="160" y="38" width="120" height="20" fill="#3a7958"/><rect x="280" y="38" width="120" height="20" fill="#d4b45c"/><text x="15" y="53">cover (1/2, 1/2)</text><rect x="160" y="78" width="60" height="20" fill="#3a7958"/><rect x="220" y="78" width="180" height="20" fill="#d4b45c"/><text x="15" y="93">cover (1/4, 3/4)</text></svg>\n"""


if __name__ == "__main__":
    print(comparison_svg(), end="")
