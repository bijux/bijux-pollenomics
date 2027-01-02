"""Finite simultaneous excursion and area-change confidence regions."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class SpatialState:
    """One complete field and its exact observation law on named outcomes."""

    name: str
    change: tuple[Fraction, ...]
    law: tuple[tuple[str, Fraction], ...]


def joint_region(
    areas: tuple[Fraction, ...], states: tuple[SpatialState, ...], outcome: str
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[tuple[Fraction, Fraction], ...]]:
    """Invert a finite observation support without assuming independent cells.

    Return the intersection and union of strictly positive cell identities and
    the paired national total and positive-area region. Under any represented
    state, its observation always lies in its own law's support, hence the
    resulting joint region and excursion sandwich cover with probability one.
    This is a conservative support-inversion construction, not a calibrated
    confidence set for any population outside the supplied finite family.
    """
    if (
        not isinstance(areas, tuple)
        or not areas
        or any(type(a) is not Fraction or a <= 0 for a in areas)
        or not isinstance(states, tuple)
        or not states
        or not isinstance(outcome, str)
        or not outcome
    ):
        raise ValueError("positive exact areas, states and observation are required")
    if any(
        not isinstance(s, SpatialState) or not isinstance(s.name, str) or not s.name
        for s in states
    ):
        raise ValueError("invalid spatial state")
    if len({s.name for s in states}) != len(states):
        raise ValueError("state identities must be unique")
    for state in states:
        if (
            not isinstance(state.name, str)
            or not state.name
            or not isinstance(state.change, tuple)
            or len(state.change) != len(areas)
            or any(type(c) is not Fraction or not -1 <= c <= 1 for c in state.change)
            or not isinstance(state.law, tuple)
            or not state.law
            or any(
                not isinstance(row, tuple)
                or len(row) != 2
                or not isinstance(row[0], str)
                or not row[0]
                or type(row[1]) is not Fraction
                or row[1] <= 0
                for row in state.law
            )
            or len({row[0] for row in state.law}) != len(state.law)
            or sum((row[1] for row in state.law), Fraction()) != 1
        ):
            raise ValueError("state, axes or observation law is invalid")
    candidates = tuple(s for s in states if outcome in {row[0] for row in s.law})
    if not candidates:
        raise ValueError("outcome has no support in the declared family")
    positive = tuple(
        {f"cell-{i}" for i, value in enumerate(s.change) if value > 0}
        for s in candidates
    )
    inner = tuple(sorted(set.intersection(*positive)))
    outer = tuple(sorted(set.union(*positive)))
    region = tuple(
        (
            sum(
                (area * value for area, value in zip(areas, s.change, strict=True)),
                Fraction(),
            ),
            sum(
                (
                    area
                    for area, value in zip(areas, s.change, strict=True)
                    if value > 0
                ),
                Fraction(),
            ),
        )
        for s in candidates
    )
    return inner, outer, region


def universally_exceeds(
    region: tuple[tuple[Fraction, Fraction], ...], total: Fraction, area: Fraction
) -> bool:
    """Require both strict thresholds at every joint region member."""
    if (
        not isinstance(region, tuple)
        or not region
        or type(total) is not Fraction
        or type(area) is not Fraction
        or any(
            not isinstance(pair, tuple)
            or len(pair) != 2
            or any(type(value) is not Fraction for value in pair)
            for pair in region
        )
    ):
        raise ValueError("nonempty exact joint region and thresholds required")
    return all(q > total and positive_area > area for q, positive_area in region)
