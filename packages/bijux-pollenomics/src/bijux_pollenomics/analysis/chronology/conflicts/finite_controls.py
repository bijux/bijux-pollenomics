"""Find finite ordered-age conflicts without filling disconnected supports."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True, slots=True)
class Control:
    """One caller-owned depth position and its complete finite age support."""

    identity: str
    ages: tuple[Fraction, ...]


@dataclass(frozen=True, slots=True)
class Conflict:
    """A minimum-cardinality conflicting subset and single-deletion witnesses."""

    controls: tuple[str, ...]
    deletion_witnesses: tuple[tuple[str, tuple[Fraction, ...]], ...]


def ordered_witness(controls: tuple[Control, ...]) -> tuple[Fraction, ...] | None:
    """Return a strictly increasing assignment, or None for finite infeasibility.

    Controls are supplied in qualified depth order; ages share a declared scale.
    Greedily choosing the least compatible age preserves every later choice.
    Empty subsets have the empty witness, while an empty age support is refused
    as missing evidence rather than reported as a scientific conflict.
    """
    if any(
        not isinstance(control.identity, str)
        or not control.identity
        or control.identity.strip() != control.identity
        or not control.ages
        or any(type(age) is not Fraction for age in control.ages)
        for control in controls
    ):
        raise ValueError("Owned controls require exact nonempty age supports")
    if len({control.identity for control in controls}) != len(controls):
        raise ValueError("Control identities must be distinct")
    chosen: list[Fraction] = []
    for control in controls:
        options = sorted(age for age in control.ages if not chosen or age > chosen[-1])
        if not options:
            return None
        chosen.append(options[0])
    return tuple(chosen)


def minimum_conflict(controls: tuple[Control, ...]) -> Conflict | None:
    """Search all subsets by size, refusing cases beyond 12 controls.

    None means the full declared finite support is feasible. A returned subset
    is minimum-cardinality for these controls, with an ordered witness for each
    single deletion. This does not identify incorrect measurements or qualify
    source ordering, radiocarbon calibration, units, or omitted age support.
    """
    if not controls or len(controls) > 12:
        raise ValueError("One to twelve fully specified controls are required")
    if ordered_witness(controls) is not None:
        return None
    for size in range(1, len(controls) + 1):
        for subset in combinations(controls, size):
            if ordered_witness(subset) is not None:
                continue
            witnesses = []
            for index, control in enumerate(subset):
                witness = ordered_witness(subset[:index] + subset[index + 1 :])
                assert witness is not None
                witnesses.append((control.identity, witness))
            return Conflict(
                tuple(control.identity for control in subset), tuple(witnesses)
            )
    raise AssertionError("An infeasible full set must contain a conflict")
