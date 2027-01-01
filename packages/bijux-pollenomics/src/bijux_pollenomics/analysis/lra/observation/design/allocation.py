"""Exact finite allocation under a joint target and observation law."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True, slots=True)
class Candidate:
    """A named lake or calibration observation with a nonnegative cost."""

    name: str
    kind: str
    cost: Fraction


@dataclass(frozen=True, slots=True)
class Atom:
    """One joint latent target, nuisance identity and future observation vector."""

    target: Fraction
    nuisance: str
    observations: tuple[bool, ...]
    mass: Fraction


@dataclass(frozen=True, slots=True)
class Allocation:
    """A design and its pre-observation expected posterior squared loss."""

    names: tuple[str, ...]
    cost: Fraction
    expected_loss: Fraction


def allocations(
    candidates: tuple[Candidate, ...], atoms: tuple[Atom, ...], budget: Fraction
) -> tuple[tuple[Allocation, ...], tuple[Allocation, ...]]:
    """Enumerate affordable designs and return all exact expected-loss minima.

    Atoms form one full joint law over the target, shared nuisance and future
    observations. Correlated errors are retained in that law, never multiplied
    as independent marginal observations. The posterior mean is used under
    squared loss. The finite search refuses more than 16 candidates.
    """
    if not candidates or len(candidates) > 16 or not atoms:
        raise ValueError("a nonempty bounded candidate set and joint law are required")
    if type(budget) is not Fraction or budget < 0:
        raise ValueError("budget must be a nonnegative exact amount")
    if any(
        not isinstance(c.name, str)
        or not c.name
        or c.name != c.name.strip()
        or not isinstance(c.kind, str)
        or c.kind not in {"lake", "calibration"}
        or type(c.cost) is not Fraction
        or c.cost < 0
        for c in candidates
    ):
        raise ValueError("candidate identities, kinds and exact costs are required")
    if len({c.name for c in candidates}) != len(candidates):
        raise ValueError("candidate identities must be distinct")
    if (
        any(
            type(a.target) is not Fraction
            or not 0 <= a.target <= 1
            or not isinstance(a.nuisance, str)
            or not a.nuisance
            or a.nuisance != a.nuisance.strip()
            or type(a.mass) is not Fraction
            or a.mass < 0
            or not isinstance(a.observations, tuple)
            or len(a.observations) != len(candidates)
            or any(type(v) is not bool for v in a.observations)
            for a in atoms
        )
        or sum((a.mass for a in atoms), Fraction()) != 1
    ):
        raise ValueError(
            "a normalized exact joint law on aligned observations is required"
        )
    designs = []
    for size in range(len(candidates) + 1):
        for indices in combinations(range(len(candidates)), size):
            cost = sum((candidates[i].cost for i in indices), Fraction())
            if cost > budget:
                continue
            groups: dict[tuple[bool, ...], list[Atom]] = {}
            for atom in atoms:
                if atom.mass:
                    key = tuple(atom.observations[i] for i in indices)
                    groups.setdefault(key, []).append(atom)
            loss = Fraction()
            for group in groups.values():
                mass = sum((a.mass for a in group), Fraction())
                first = sum((a.mass * a.target for a in group), Fraction())
                second = sum((a.mass * a.target**2 for a in group), Fraction())
                loss += second - first**2 / mass
            designs.append(
                Allocation(tuple(candidates[i].name for i in indices), cost, loss)
            )
    optimum = min(d.expected_loss for d in designs)
    return tuple(designs), tuple(d for d in designs if d.expected_loss == optimum)


def calibration_example() -> tuple[tuple[Candidate, ...], tuple[Atom, ...]]:
    """Two identical lake responses and two correlated PPE measurements."""
    candidates = (
        Candidate("lake-a", "lake", Fraction(1)),
        Candidate("lake-b", "lake", Fraction(1)),
        Candidate("ppe-a", "calibration", Fraction(1)),
        Candidate("ppe-b", "calibration", Fraction(1)),
    )
    atoms = []
    for target in (False, True):
        for productivity in (False, True):
            for shared_error, error_mass in (
                (False, Fraction(3, 4)),
                (True, Fraction(1, 4)),
            ):
                lake = target != productivity
                ppe = productivity != shared_error
                atoms.append(
                    Atom(
                        Fraction(int(target)),
                        f"ppe-{int(productivity)}-error-{int(shared_error)}",
                        (lake, lake, ppe, ppe),
                        error_mass / 4,
                    )
                )
    return candidates, tuple(atoms)


def synthetic_frontier_svg() -> str:
    """Plot exact expected-loss optima under the stated synthetic budget."""
    candidates, atoms = calibration_example()
    values = tuple(
        allocations(candidates, atoms, Fraction(budget))[1][0].expected_loss
        for budget in range(3)
    )
    points = "".join(
        f'<circle cx="{80 + 120 * i}" cy="{180 - float(value) * 400:g}" r="4" fill="#346b9e"/>'
        for i, value in enumerate(values)
    )
    labels = "".join(
        f'<text x="{67 + 120 * i}" y="205" font-size="12">{i}: {value}</text>'
        for i, value in enumerate(values)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="235" viewBox="0 0 420 235" role="img" aria-label="Synthetic expected posterior loss by budget">
<rect width="420" height="235" fill="white"/><path d="M60 35 V180 H370" fill="none" stroke="black"/>{points}{labels}
<text x="65" y="22" font-size="13">Synthetic expected squared loss</text><text x="85" y="225" font-size="13">budget: exact loss</text></svg>\n"""


if __name__ == "__main__":
    print(synthetic_frontier_svg(), end="")
