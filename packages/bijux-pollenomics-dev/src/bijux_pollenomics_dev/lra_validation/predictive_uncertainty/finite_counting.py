"""Exact conditional pollen-count moments for an explicit finite spatial law."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import comb
import re
from typing import TypeGuard


@dataclass(frozen=True)
class PollenAtom:
    """One identified atom; a missing probability vector denotes a refusal."""

    atom_id: str
    mass: Fraction
    probabilities: tuple[Fraction, ...] | None
    identity_sha256: str


@dataclass(frozen=True)
class CountingMixture:
    """Conditional finite-law result; no combined interval is asserted."""

    taxa: tuple[str, ...]
    atoms: tuple[PollenAtom, ...]
    effort: int
    effort_evidence_sha256: str
    status: str
    mean_fraction: tuple[Fraction, ...] | None
    fraction_covariance: tuple[tuple[Fraction, ...], ...] | None
    marginal_count_cdfs: tuple[tuple[Fraction, ...], ...] | None
    intervals: None = None


def _digest(value: object) -> TypeGuard[str]:
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _vector(values: tuple[Fraction, ...], size: int) -> None:
    if (
        type(values) is not tuple
        or len(values) != size
        or any(type(value) is not Fraction for value in values)
    ):
        raise ValueError("An exact probability is required for every taxon")
    if (
        any(
            value < 0 or value > 1 or value.denominator.bit_length() > 64
            for value in values
        )
        or sum(values, Fraction()) != 1
    ):
        raise ValueError("Probabilities must be bounded exact fractions summing to one")


def finite_counting_mixture(
    taxa: tuple[str, ...],
    atoms: tuple[PollenAtom, ...],
    *,
    effort: int,
    effort_evidence_sha256: str,
) -> CountingMixture:
    """Compose a declared finite atom law with iid multinomial counts.

    This bounded exact model does not authenticate atoms, effort, independence
    or field coverage; positive refused mass withholds unconditional quantities.
    """
    if (
        type(taxa) is not tuple
        or not 1 <= len(taxa) <= 8
        or len(set(taxa)) != len(taxa)
        or any(
            type(name) is not str or not name or name != name.strip() for name in taxa
        )
    ):
        raise ValueError("Require 1–8 distinct named taxa")
    if (
        type(atoms) is not tuple
        or not 1 <= len(atoms) <= 16
        or any(type(atom) is not PollenAtom for atom in atoms)
    ):
        raise ValueError("Require 1–16 typed finite-law atoms")
    if (
        type(effort) is not int
        or not 1 <= effort <= 64
        or not _digest(effort_evidence_sha256)
    ):
        raise ValueError("Declared effort or evidence identity is invalid")
    ids = [atom.atom_id for atom in atoms]
    if any(
        type(name) is not str or not name or name != name.strip() for name in ids
    ) or len(set(ids)) != len(ids):
        raise ValueError("Atom identities must be unique canonical strings")
    for atom in atoms:
        if (
            type(atom.mass) is not Fraction
            or not 0 <= atom.mass <= 1
            or atom.mass.denominator.bit_length() > 64
            or not _digest(atom.identity_sha256)
        ):
            raise ValueError("Atom mass or identity is invalid")
        if atom.probabilities is not None:
            _vector(atom.probabilities, len(taxa))
    if sum((atom.mass for atom in atoms), Fraction()) != 1:
        raise ValueError("Complete atom mass must equal one")
    if any(atom.mass > 0 and atom.probabilities is None for atom in atoms):
        return CountingMixture(
            taxa, atoms, effort, effort_evidence_sha256, "withheld", None, None, None
        )
    active = tuple(
        atom for atom in atoms if atom.mass and atom.probabilities is not None
    )
    mean = tuple(
        sum(
            (
                atom.mass * atom.probabilities[i]
                for atom in active
                if atom.probabilities is not None
            ),
            Fraction(),
        )
        for i in range(len(taxa))
    )
    covariance = tuple(
        tuple(
            sum(
                (
                    atom.mass
                    * (
                        (atom.probabilities[i] if i == j else 0)
                        - atom.probabilities[i] * atom.probabilities[j]
                    )
                    / effort
                    + atom.mass
                    * (atom.probabilities[i] - mean[i])
                    * (atom.probabilities[j] - mean[j])
                    for atom in active
                    if atom.probabilities is not None
                ),
                Fraction(),
            )
            for j in range(len(taxa))
        )
        for i in range(len(taxa))
    )
    cdfs = []
    for i in range(len(taxa)):
        running = Fraction()
        values = []
        for k in range(effort + 1):
            running += sum(
                (
                    atom.mass
                    * comb(effort, k)
                    * atom.probabilities[i] ** k
                    * (1 - atom.probabilities[i]) ** (effort - k)
                    for atom in active
                    if atom.probabilities is not None
                ),
                Fraction(),
            )
            values.append(running)
        cdfs.append(tuple(values))
    return CountingMixture(
        taxa,
        atoms,
        effort,
        effort_evidence_sha256,
        "complete",
        mean,
        covariance,
        tuple(cdfs),
    )


def iid_count_tv_bound(
    first: tuple[Fraction, ...], second: tuple[Fraction, ...], *, effort: int
) -> Fraction:
    """Bound count-law total variation under iid categorical sampling."""
    if type(effort) is not int or not 1 <= effort <= 64 or not 1 <= len(first) <= 8:
        raise ValueError("A bounded positive effort and taxon axis are required")
    _vector(first, len(first))
    _vector(second, len(first))
    delta = (
        sum((abs(a - b) for a, b in zip(first, second, strict=True)), Fraction()) / 2
    )
    return 1 - (1 - delta) ** effort
