"""Minimum removals that restore finite ordered-age feasibility."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from .finite_controls import Control, ordered_witness


@dataclass(frozen=True, slots=True)
class Repair:
    """One minimum removal set and a witness for the retained controls."""

    removed: tuple[str, ...]
    retained: tuple[str, ...]
    witness: tuple[Fraction, ...]


def minimum_removals(controls: tuple[Control, ...]) -> tuple[Repair, ...]:
    """Enumerate every smallest feasible removal under the finite support model.

    All smaller cardinalities are exhausted before reporting a repair. The
    resulting mathematical exclusions do not identify any erroneous date.
    Empty source support is unavailable evidence and is refused, not repaired.
    """
    if not controls or len(controls) > 12:
        raise ValueError("one to twelve fully specified controls are required")
    # Validate the complete input before considering any removal.
    ordered_witness(controls)
    for count in range(len(controls) + 1):
        found = []
        for indices in combinations(range(len(controls)), count):
            removed = set(indices)
            retained = tuple(c for i, c in enumerate(controls) if i not in removed)
            witness = ordered_witness(retained)
            if witness is not None:
                found.append(
                    Repair(
                        tuple(controls[i].identity for i in indices),
                        tuple(c.identity for c in retained),
                        witness,
                    )
                )
        if found:
            return tuple(found)
    raise AssertionError("removing every control must be feasible")
