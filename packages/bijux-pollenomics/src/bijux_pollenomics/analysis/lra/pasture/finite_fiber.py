"""Sharp pasture contrasts over a declared finite coupled response family."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class History:
    """Common-source seasonal states, positive productivity and one proxy value."""

    identity: str
    old: tuple[Fraction, Fraction, Fraction, Fraction]
    new: tuple[Fraction, Fraction, Fraction, Fraction]
    grass_response: Fraction
    cereal_response: Fraction
    pasture_grass: Fraction = Fraction(1)
    natural_grass: Fraction = Fraction(1)


def bounds(
    histories: tuple[History, ...],
    observed: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    *,
    new_pasture_proxy: Fraction | None = None,
) -> tuple[Fraction, Fraction, tuple[str, ...], tuple[str, ...]] | None:
    """Return sharp pasture-change bounds and all extremal history identities.

    Each four-part state is disjoint pasture, natural open, cereal and other.
    Identical grass and cereal response coefficients are used in both periods.
    The finite history family is the declared joint cover and response support.
    """
    if (
        not isinstance(histories, tuple)
        or not histories
        or any(not isinstance(h, History) for h in histories)
    ):
        raise ValueError("a nonempty finite history family is required")
    if (
        not isinstance(observed, tuple)
        or len(observed) != 2
        or any(not isinstance(p, tuple) or len(p) != 2 for p in observed)
        or any(type(v) is not Fraction or v < 0 for pair in observed for v in pair)
        or (
            new_pasture_proxy is not None
            and (
                type(new_pasture_proxy) is not Fraction
                or not 0 <= new_pasture_proxy <= 1
            )
        )
    ):
        raise ValueError(
            "two exact nonnegative observations and a valid proxy are required"
        )
    names: set[str] = set()
    possible: list[tuple[str, Fraction]] = []
    for h in histories:
        if (
            not isinstance(h.identity, str)
            or not h.identity.strip()
            or h.identity != h.identity.strip()
            or h.identity in names
            or any(
                not isinstance(state, tuple)
                or len(state) != 4
                or any(type(x) is not Fraction or not 0 <= x <= 1 for x in state)
                or sum(state, Fraction()) != 1
                for state in (h.old, h.new)
            )
            or type(h.grass_response) is not Fraction
            or h.grass_response <= 0
            or type(h.cereal_response) is not Fraction
            or h.cereal_response <= 0
            or any(
                type(a) is not Fraction or not 0 <= a <= 1
                for a in (h.pasture_grass, h.natural_grass)
            )
        ):
            raise ValueError(
                "distinct named histories need disjoint closed cover and positive exact responses"
            )
        names.add(h.identity)
        predictions = tuple(
            (
                h.grass_response * (h.pasture_grass * s[0] + h.natural_grass * s[1]),
                h.cereal_response * s[2],
            )
            for s in (h.old, h.new)
        )
        if predictions == observed and (
            new_pasture_proxy is None or h.new[0] == new_pasture_proxy
        ):
            possible.append((h.identity, h.new[0] - h.old[0]))
    if not possible:
        return None
    lo, hi = min(x[1] for x in possible), max(x[1] for x in possible)
    return (
        lo,
        hi,
        tuple(x[0] for x in possible if x[1] == lo),
        tuple(x[0] for x in possible if x[1] == hi),
    )
