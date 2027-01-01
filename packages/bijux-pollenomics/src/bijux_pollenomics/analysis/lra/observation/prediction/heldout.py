"""Exact shared-nuisance predictive tables for a held-out binary outcome."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True, slots=True)
class Atom:
    """One full joint training, test and shared-calibration realization."""

    nuisance: str
    training: bool
    test: bool
    mass: Fraction


def validate_lineage(
    training: tuple[str, ...], test: str, physical: dict[str, str]
) -> None:
    """Require known, disjoint physical units, including known archive aliases."""
    names = (*training, test)
    if not training or any(
        not isinstance(name, str)
        or not name
        or name != name.strip()
        or name not in physical
        for name in names
    ):
        raise ValueError(
            "every training and test identity needs a physical-unit mapping"
        )
    if any(
        not isinstance(physical[name], str)
        or not physical[name].strip()
        or physical[name] != physical[name].strip()
        for name in names
    ):
        raise ValueError("physical-unit identities must be nonempty")
    if physical[test] in {physical[name] for name in training}:
        raise ValueError("held-out unit overlaps a training physical unit")


def predictive(
    atoms: tuple[Atom, ...], observed_training: bool
) -> tuple[dict[bool, Fraction], dict[str, dict[bool, Fraction]]]:
    """Return posterior predictive and per-nuisance conditional test laws.

    A row carries both observations under the same nuisance realization. A
    nuisance with zero probability of the observed training datum is excluded
    from the conditional frequentist comparison because it is undefined there.
    """
    if (
        not atoms
        or type(observed_training) is not bool
        or any(
            not isinstance(a.nuisance, str)
            or not a.nuisance.strip()
            or type(a.training) is not bool
            or type(a.test) is not bool
            or type(a.mass) is not Fraction
            or a.mass < 0
            for a in atoms
        )
        or sum((a.mass for a in atoms), Fraction()) != 1
    ):
        raise ValueError("a normalized joint distribution is required")
    selected = tuple(a for a in atoms if a.training == observed_training and a.mass)
    total = sum((a.mass for a in selected), Fraction())
    if not total:
        raise ValueError("the training observation has zero probability")
    marginal = {
        v: sum((a.mass for a in selected if a.test == v), Fraction()) / total
        for v in (False, True)
    }
    by_nuisance = {}
    for nuisance in sorted({a.nuisance for a in selected}):
        subset = tuple(a for a in selected if a.nuisance == nuisance)
        mass = sum((a.mass for a in subset), Fraction())
        by_nuisance[nuisance] = {
            v: sum((a.mass for a in subset if a.test == v), Fraction()) / mass
            for v in (False, True)
        }
    return marginal, by_nuisance


def calibrated_regions(
    conditional: dict[str, dict[bool, Fraction]], alpha: Fraction
) -> tuple[tuple[bool, ...], ...]:
    """Find all smallest regions with conditional coverage for every nuisance."""
    if (
        not conditional
        or type(alpha) is not Fraction
        or not 0 <= alpha < 1
        or any(
            set(law) != {False, True}
            or any(type(x) is not Fraction or x < 0 for x in law.values())
            or sum(law.values(), Fraction()) != 1
            for law in conditional.values()
        )
    ):
        raise ValueError("normalized nuisance-specific laws and alpha are required")
    for size in range(3):
        valid = tuple(
            region
            for region in combinations((False, True), size)
            if all(
                sum((law[v] for v in region), Fraction()) >= 1 - alpha
                for law in conditional.values()
            )
        )
        if valid:
            return valid
    raise AssertionError("the complete outcome space always has coverage one")


def synthetic_joint() -> tuple[Atom, ...]:
    """Shared binary chronology/PPE state with conditionally independent data."""
    atoms = []
    for nuisance in (False, True):
        for training in (False, True):
            for test in (False, True):
                p_train = Fraction(3, 4) if training == nuisance else Fraction(1, 4)
                p_test = Fraction(3, 4) if test == nuisance else Fraction(1, 4)
                atoms.append(
                    Atom(
                        f"joint-state-{int(nuisance)}",
                        training,
                        test,
                        p_train * p_test / 2,
                    )
                )
    return tuple(atoms)


def comparison_svg() -> str:
    """Display joint-model and incorrectly independent predictive probabilities."""
    correct = predictive(synthetic_joint(), True)[0][True]
    independent = Fraction(1, 2)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="460" height="160" viewBox="0 0 460 160" role="img" aria-label="Synthetic probability of a positive held-out observation">
<rect width="460" height="160" fill="white"/><text x="10" y="22" font-size="13">Synthetic held-out positive probability</text><rect x="180" y="40" width="{float(correct) * 240:g}" height="25" fill="#346b9e"/><text x="10" y="57" font-size="12">Shared nuisance: {correct}</text><rect x="180" y="80" width="{float(independent) * 240:g}" height="25" fill="#8c8c8c"/><text x="10" y="97" font-size="12">Independent redraw: {independent}</text><text x="10" y="135" font-size="12">Conditional on a positive training observation</text></svg>\n'''


if __name__ == "__main__":
    print(comparison_svg(), end="")
