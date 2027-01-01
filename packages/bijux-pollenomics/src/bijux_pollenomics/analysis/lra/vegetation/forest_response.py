"""Exact paired forest-cover response with variable productivity."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class State:
    """Forest fraction and positive forest/nonforest productivity ratio."""

    forest: Fraction
    productivity: Fraction

    def pollen(self) -> Fraction:
        if (
            type(self.forest) is not Fraction
            or not 0 <= self.forest <= 1
            or type(self.productivity) is not Fraction
            or self.productivity <= 0
        ):
            raise ValueError(
                "unit forest cover and positive exact productivity required"
            )
        numerator = self.forest * self.productivity
        return numerator / (numerator + 1 - self.forest)


def contrast_bounds(
    scenarios: tuple[tuple[State, State], ...], observed: tuple[Fraction, Fraction]
) -> tuple[Fraction, Fraction]:
    """Bound younger-minus-older forest over complete feasible paired states."""
    if (
        not scenarios
        or len(observed) != 2
        or any(type(p) is not Fraction or not 0 <= p <= 1 for p in observed)
    ):
        raise ValueError("nonempty scenarios and two exact pollen shares required")
    values = []
    for first, second in scenarios:
        if (first.pollen(), second.pollen()) != observed:
            raise ValueError("scenario is incompatible with observed pollen")
        values.append(second.forest - first.forest)
    return min(values), max(values)


def comparison_svg() -> str:
    """Plot admitted synthetic cover contrasts."""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="460" height="155" role="img" aria-label="Synthetic forest cover contrasts">
<rect width="460" height="155" fill="white"/><text x="10" y="18">Same pollen shares, different forest change</text><path d="M230 28 V130" stroke="black"/><rect x="130" y="35" width="100" height="20" fill="#b75a4a"/><rect x="230" y="95" width="67" height="20" fill="#3a7958"/><text x="10" y="49">falling: −1/2</text><text x="10" y="79">constant: 0</text><text x="10" y="109">rising: 1/3</text><text x="210" y="145">zero</text></svg>\n"""


if __name__ == "__main__":
    print(comparison_svg(), end="")
