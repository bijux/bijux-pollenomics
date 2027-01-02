"""Enumerate a bounded synthetic soil and climate rotation automaton."""

from dataclasses import dataclass
from itertools import product

MODES = ("C", "F", "A")  # cultivation, fallow, permanent abandonment


@dataclass(frozen=True)
class RotationFrame:
    """A finite annual chronology and integrated cultivated-area constraint.

    The equally sized synthetic unit has initial soil state two. Cultivation
    consumes one unit, fallow recovers the annual binary climate amount up to
    two, and abandonment is absorbing. No Swedish source is asserted.
    """

    years: tuple[int, ...]
    allowed: tuple[tuple[str, ...], ...]
    minimum: int
    maximum: int

    def __post_init__(self) -> None:
        if (
            type(self.years) is not tuple
            or type(self.allowed) is not tuple
            or any(type(row) is not tuple for row in self.allowed)
            or any(type(mode) is not str for row in self.allowed for mode in row)
        ):
            raise ValueError("Require immutable annual and mode axes")
        n = len(self.years)
        if (
            not 1 <= n <= 6
            or any(type(y) is not int for y in self.years)
            or any(b != a + 1 for a, b in zip(self.years, self.years[1:], strict=False))
            or len(self.allowed) != n
            or any(
                not a or len(a) != len(set(a)) or set(a) - set(MODES)
                for a in self.allowed
            )
            or type(self.minimum) is not int
            or type(self.maximum) is not int
            or not 0 <= self.minimum <= self.maximum <= n
        ):
            raise ValueError(
                "Require ordered annual support, allowed modes and feasible count bounds"
            )


@dataclass(frozen=True, order=True)
class History:
    """A full admitted path, its climate, and post-year soil states."""

    modes: tuple[str, ...]
    climate: tuple[int, ...]
    soil: tuple[int, ...]


def reachable(frame: RotationFrame) -> tuple[History, ...]:
    """Exhaustively enumerate all feasible histories within the explicit cap."""
    result: list[History] = []

    def visit(
        modes: tuple[str, ...], climate: tuple[int, ...], soil: tuple[int, ...]
    ) -> None:
        i = len(modes)
        if i == len(frame.years):
            if frame.minimum <= modes.count("C") <= frame.maximum:
                result.append(History(modes, climate, soil))
            return
        previous_soil = soil[-1] if soil else 2
        for mode, weather in product(frame.allowed[i], (0, 1)):
            if modes and modes[-1] == "A" and mode != "A":
                continue
            if mode == "C":
                if previous_soil == 0:
                    continue
                next_soil = previous_soil - 1
            elif mode == "F":
                next_soil = min(2, previous_soil + weather)
            else:
                next_soil = previous_soil
            visit(modes + (mode,), climate + (weather,), soil + (next_soil,))

    visit((), (), ())
    return tuple(sorted(result))


def outer_count_status(frame: RotationFrame) -> str:
    """A coarse outer interval detects exclusion but cannot establish feasibility."""
    lower = sum(options == ("C",) for options in frame.allowed)
    upper = sum("C" in options for options in frame.allowed)
    if frame.maximum < lower or frame.minimum > upper:
        return "excluded-by-outer-bound"
    return "unresolved"
