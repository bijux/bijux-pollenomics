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
    return """<svg xmlns="http://www.w3.org/2000/svg" width="420" height="130" role="img" aria-label="Synthetic forest cover contrasts">
<rect width="420" height="130" fill="white"/><text x="15" y="20">Same pollen shares, different forest change</text><text x="15" y="50">falling cover: −1/2</text><text x="15" y="75">constant cover: 0</text><text x="15" y="100">fixed productivity, rising cover: 1/3</text></svg>\n"""


if __name__ == "__main__":
    print(comparison_svg(), end="")
