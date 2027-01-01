"""Finite genetic-pollen joint likelihoods with explicit dependence checks."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Atom:
    """One joint latent history, two binary observations and its mass."""

    history: str
    genetic: bool
    pollen: bool
    mass: Fraction


def joint_posterior(
    atoms: tuple[Atom, ...],
    genetic: bool,
    pollen: bool,
    *,
    require_conditional_independence: bool = False,
) -> dict[str, Fraction]:
    """Condition the supplied complete joint law on two observations.

    If conditional independence is requested, verify it for each positive-mass
    history from the complete joint law. A checked model is not empirical proof
    that a real genetic and pollen sampling process follows that model.
    """
    if (
        not atoms
        or type(genetic) is not bool
        or type(pollen) is not bool
        or any(
            type(atom.history) is not str
            or not atom.history
            or atom.history != atom.history.strip()
            or type(atom.genetic) is not bool
            or type(atom.pollen) is not bool
            or type(atom.mass) is not Fraction
            or atom.mass < 0
            for atom in atoms
        )
        or sum((atom.mass for atom in atoms), Fraction()) != 1
    ):
        raise ValueError(
            "A normalized finite joint law and binary observations are required"
        )
    histories = sorted({atom.history for atom in atoms})
    weights = {
        h: sum((a.mass for a in atoms if a.history == h), Fraction()) for h in histories
    }
    if require_conditional_independence:
        for h, weight in weights.items():
            if not weight:
                continue
            for x in (False, True):
                for y in (False, True):
                    px = sum(
                        (a.mass for a in atoms if a.history == h and a.genetic == x),
                        Fraction(),
                    )
                    py = sum(
                        (a.mass for a in atoms if a.history == h and a.pollen == y),
                        Fraction(),
                    )
                    pxy = sum(
                        (
                            a.mass
                            for a in atoms
                            if a.history == h and a.genetic == x and a.pollen == y
                        ),
                        Fraction(),
                    )
                    if pxy * weight != px * py:
                        raise ValueError("Conditional independence is not satisfied")
    joint = {
        h: sum(
            (
                a.mass
                for a in atoms
                if a.history == h and a.genetic is genetic and a.pollen is pollen
            ),
            Fraction(),
        )
        for h in histories
    }
    evidence = sum(joint.values(), Fraction())
    if not evidence:
        raise ValueError("The observed pair has zero evidence under the stated law")
    return {h: mass / evidence for h, mass in joint.items()}
