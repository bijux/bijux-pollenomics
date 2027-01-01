"""Exact paired-contrast variance over finite declared joint laws."""

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Atom:
    """One jointly admitted pair and its probability mass."""

    first: Fraction
    second: Fraction
    mass: Fraction


def contrast_variance(law: tuple[Atom, ...]) -> Fraction:
    """Compute Var(first - second) without replacing the supplied coupling."""
    if (
        not law
        or any(
            type(value) is not Fraction
            for atom in law
            for value in (atom.first, atom.second, atom.mass)
        )
        or any(atom.mass < 0 for atom in law)
        or sum((atom.mass for atom in law), Fraction()) != 1
    ):
        raise ValueError("A nonempty normalized rational joint law is required")
    mean = sum((a.mass * (a.first - a.second) for a in law), Fraction())
    return sum((a.mass * (a.first - a.second - mean) ** 2 for a in law), Fraction())


def coupling_extrema(laws: tuple[tuple[Atom, ...], ...]) -> tuple[Fraction, Fraction]:
    """Find contrast-variance extrema over a finite family with fixed marginals."""
    if not laws:
        raise ValueError("At least one joint law is required")
    baseline = None
    values = []
    for law in laws:
        values.append(contrast_variance(law))
        first: dict[Fraction, Fraction] = defaultdict(Fraction)
        second: dict[Fraction, Fraction] = defaultdict(Fraction)
        for atom in law:
            if atom.mass:
                first[atom.first] += atom.mass
                second[atom.second] += atom.mass
        marginals = (dict(first), dict(second))
        if baseline is not None and baseline != marginals:
            raise ValueError("Every admitted coupling must have the same marginals")
        baseline = marginals
    return min(values), max(values)


def conditional_variance_components(law: tuple[Atom, ...]) -> tuple[Fraction, Fraction]:
    """Return E[Var(second | first)] and Var(E[second | first]).

    The supplied rational law is the joint distribution, not an independence
    assumption. Zero-mass states are ignored; the result says nothing about
    whether the law is appropriate for a source or its sampling process.
    """
    contrast_variance(law)  # Apply the same normalized joint-law admission.
    groups: dict[Fraction, list[Atom]] = defaultdict(list)
    for atom in law:
        if atom.mass:
            groups[atom.first].append(atom)
    means: list[tuple[Fraction, Fraction]] = []
    within = Fraction()
    for atoms in groups.values():
        mass = sum((atom.mass for atom in atoms), Fraction())
        mean = sum((atom.mass * atom.second for atom in atoms), Fraction()) / mass
        means.append((mass, mean))
        within += sum(
            (atom.mass * (atom.second - mean) ** 2 for atom in atoms), Fraction()
        )
    overall = sum((mass * mean for mass, mean in means), Fraction())
    between = sum((mass * (mean - overall) ** 2 for mass, mean in means), Fraction())
    return within, between
