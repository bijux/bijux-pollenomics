"""Finite joint genetic and pollen observation fibers on a shared chronology."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Atom:
    """One latent demographic/land-use state and joint observation outcome."""

    history: str
    chronology: str
    cultivation: Fraction
    ecological_change: Fraction
    genetic_continuity: bool
    genetic: bool
    pollen: bool
    mass: Fraction


@dataclass(frozen=True, slots=True)
class Fiber:
    """All possible cultivation values and ecological features in a fiber."""

    histories: tuple[str, ...]
    cultivation_values: tuple[Fraction, ...]
    continuity_possible: bool
    ecological_change_forced: bool


def _validate(atoms: tuple[Atom, ...]) -> None:
    if (
        not atoms
        or any(
            not isinstance(a.history, str)
            or not a.history.strip()
            or a.history != a.history.strip()
            or not isinstance(a.chronology, str)
            or not a.chronology.strip()
            or a.chronology != a.chronology.strip()
            or type(a.cultivation) is not Fraction
            or type(a.ecological_change) is not Fraction
            or type(a.genetic_continuity) is not bool
            or type(a.genetic) is not bool
            or type(a.pollen) is not bool
            or type(a.mass) is not Fraction
            or a.mass < 0
            for a in atoms
        )
        or sum((a.mass for a in atoms), Fraction(0)) != 1
    ):
        raise ValueError("a normalized finite law with named latent states is required")


def observation_fiber(
    atoms: tuple[Atom, ...], *, chronology: str, pollen: bool, genetic: bool | None
) -> Fiber:
    """Retain positive-mass states under the same declared chronology."""
    _validate(atoms)
    if (
        not isinstance(chronology, str)
        or not chronology.strip()
        or chronology != chronology.strip()
        or type(pollen) is not bool
        or (genetic is not None and type(genetic) is not bool)
    ):
        raise ValueError("a named chronology and binary observations are required")
    selected = tuple(
        a
        for a in atoms
        if a.mass > 0
        and a.chronology == chronology
        and a.pollen is pollen
        and (genetic is None or a.genetic is genetic)
    )
    if not selected:
        raise ValueError("observation has no support under this joint law")
    return Fiber(
        tuple(sorted({a.history for a in selected})),
        tuple(sorted({a.cultivation for a in selected})),
        any(a.genetic_continuity for a in selected),
        all(a.ecological_change != 0 for a in selected),
    )


def _latent_key(atom: Atom) -> tuple[str, str, Fraction, Fraction, bool]:
    return (
        atom.history,
        atom.chronology,
        atom.cultivation,
        atom.ecological_change,
        atom.genetic_continuity,
    )


def conditionally_independent(atoms: tuple[Atom, ...]) -> bool:
    """Check G independent of P conditional on every declared latent field."""
    _validate(atoms)
    for state in {_latent_key(a) for a in atoms}:
        group = tuple(a for a in atoms if _latent_key(a) == state)
        total = sum((a.mass for a in group), Fraction(0))
        if total == 0:
            continue
        for genetic in (False, True):
            for pollen in (False, True):
                pg = sum((a.mass for a in group if a.genetic is genetic), Fraction(0))
                pp = sum((a.mass for a in group if a.pollen is pollen), Fraction(0))
                pgp = sum(
                    (
                        a.mass
                        for a in group
                        if a.genetic is genetic and a.pollen is pollen
                    ),
                    Fraction(0),
                )
                if pgp * total != pg * pp:
                    return False
    return True
