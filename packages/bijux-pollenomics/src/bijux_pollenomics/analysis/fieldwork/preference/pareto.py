"""Finite Pareto comparisons without imputing missing attributes."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Candidate:
    """Named candidate with oriented, dimensionless synthetic attributes."""

    name: str
    values: tuple[Fraction | None, ...]


def compare(
    candidates: tuple[Candidate, ...],
) -> tuple[tuple[str, tuple[str, ...] | None], ...]:
    """List known dominators; missing candidates or peers make empty results unresolved.

    A nonempty dominator list is conclusive even if other candidates are
    incomplete. None means that no dominator was found but missing information
    prevents certifying nondominance.
    """
    if not candidates:
        raise ValueError("a finite nonempty candidate set is required")
    width = len(candidates[0].values)
    if (
        not width
        or any(
            not isinstance(c.name, str) or not c.name or c.name != c.name.strip()
            for c in candidates
        )
        or len({c.name for c in candidates}) != len(candidates)
        or any(
            len(c.values) != width
            or any(v is not None and type(v) is not Fraction for v in c.values)
            for c in candidates
        )
    ):
        raise ValueError(
            "distinct identities and aligned exact attributes are required"
        )
    incomplete = any(None in c.values for c in candidates)
    result = []
    for candidate in candidates:
        if None in candidate.values:
            result.append((candidate.name, None))
            continue
        dominators = []
        for other in candidates:
            if None in other.values:
                continue
            # Both tuples have been checked for None; compare pairwise without
            # replacing unknown evidence by numerical values.
            pairs = tuple(zip(other.values, candidate.values, strict=True))
            if all(
                a is not None and b is not None and a >= b for a, b in pairs
            ) and any(a is not None and b is not None and a > b for a, b in pairs):
                dominators.append(other.name)
        result.append(
            (
                candidate.name,
                tuple(dominators) if dominators or not incomplete else None,
            )
        )
    return tuple(result)


def score(values: tuple[Fraction, ...], weights: tuple[Fraction, ...]) -> Fraction:
    """Evaluate a predeclared strictly increasing linear utility."""
    if (
        not values
        or len(values) != len(weights)
        or any(type(v) is not Fraction for v in (*values, *weights))
        or any(w <= 0 for w in weights)
    ):
        raise ValueError("aligned exact scores and strictly positive weights required")
    return sum((v * w for v, w in zip(values, weights, strict=True)), Fraction())


def synthetic_figure() -> str:
    """Draw exact utility scenarios for two incomparable candidates."""
    cases = ((Fraction(3, 4), Fraction(1, 4)), (Fraction(1, 4), Fraction(3, 4)))
    bars = []
    for i, weights in enumerate(cases):
        for j, value in enumerate(
            ((Fraction(1), Fraction()), (Fraction(), Fraction(1)))
        ):
            s = score(value, weights)
            bars.append(
                f'<rect x="{140 + 115 * i}" y="{145 - float(s) * 120:g}" width="25" height="{float(s) * 120:g}" fill="{("#346b9e", "#bf6a31")[j]}" transform="translate({j * 30} 0)"/>'
            )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200" role="img" aria-label="Synthetic utility reversal"><rect width="400" height="200" fill="white"/>'
        + "".join(bars)
        + '<text x="10" y="18" font-size="12">Synthetic utility: blue A, orange B</text><text x="130" y="170" font-size="12">3:1 weights</text><text x="245" y="170" font-size="12">1:3 weights</text><text x="10" y="190" font-size="12">dimensionless scores, positive weights</text></svg>\n'
    )


if __name__ == "__main__":
    print(synthetic_figure(), end="")
