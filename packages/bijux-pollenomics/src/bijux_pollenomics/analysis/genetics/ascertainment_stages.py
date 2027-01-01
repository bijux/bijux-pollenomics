"""Finite joint ancient-sample ascertainment, without stage independence."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class StageAtom:
    """One group and joint burial, discovery and sequencing outcome."""

    group_one: bool
    burial: bool | None
    discovery: bool | None
    sequenced: bool | None
    mass: Fraction


def selected_group_fraction(atoms: tuple[StageAtom, ...]) -> Fraction:
    """Compute group-one fraction among fully selected records under a joint law."""
    if (
        not atoms
        or any(
            type(a.group_one) is not bool
            or type(a.mass) is not Fraction
            or a.mass < 0
            or any(
                stage is not None and type(stage) is not bool
                for stage in (a.burial, a.discovery, a.sequenced)
            )
            for a in atoms
        )
        or sum((a.mass for a in atoms), Fraction(0)) != 1
    ):
        raise ValueError("a normalized finite joint ascertainment law is required")
    if any(
        a.mass > 0
        and any(stage is None for stage in (a.burial, a.discovery, a.sequenced))
        for a in atoms
    ):
        raise ValueError("unknown ascertainment stage prevents a selected fraction")
    selected = tuple(a for a in atoms if a.burial and a.discovery and a.sequenced)
    total = sum((a.mass for a in selected), Fraction(0))
    if total == 0:
        raise ValueError("the joint selection event has zero probability")
    return sum((a.mass for a in selected if a.group_one), Fraction(0)) / total
