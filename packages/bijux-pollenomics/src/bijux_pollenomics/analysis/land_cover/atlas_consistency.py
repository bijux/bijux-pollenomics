"""Exact fixed-mask atlas enclosures and finite common-field certificates."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Target:
    """Exact scientific identity shared by a map and its national result."""

    period: str
    taxon: str
    unit: str
    source_revision: str


@dataclass(frozen=True, slots=True)
class Cell:
    """One land-mask fragment with rounded cover enclosure and error bounds."""

    identity: str
    area: Fraction
    lower: Fraction
    upper: Fraction
    rounding: Fraction
    numerical_error: Fraction


@dataclass(frozen=True, slots=True)
class Field:
    """One complete candidate field on the ordered mask."""

    identity: str
    cells: tuple[str, ...]
    values: tuple[Fraction, ...]


@dataclass(frozen=True, slots=True)
class Constraint:
    """A regional, national or lake linear response on the same ordered cells."""

    identity: str
    target: Target
    cells: tuple[str, ...]
    weights: tuple[Fraction, ...]
    lower: Fraction
    upper: Fraction


def _name(value: object) -> bool:
    return type(value) is str and bool(value) and value == value.strip()


def _target(target: Target) -> None:
    if not isinstance(target, Target) or not all(
        _name(v)
        for v in (target.period, target.taxon, target.unit, target.source_revision)
    ):
        raise ValueError("a complete scientific target identity is required")


def _mask(cells: tuple[Cell, ...]) -> Fraction:
    if not isinstance(cells, tuple) or not cells:
        raise ValueError("a retained nonempty mask is required")
    seen: set[str] = set()
    for cell in cells:
        if (
            not isinstance(cell, Cell)
            or not _name(cell.identity)
            or cell.identity in seen
            or any(
                type(v) is not Fraction
                for v in (
                    cell.area,
                    cell.lower,
                    cell.upper,
                    cell.rounding,
                    cell.numerical_error,
                )
            )
            or cell.area < 0
            or not 0 <= cell.lower <= cell.upper <= 1
            or cell.rounding < 0
            or cell.numerical_error < 0
        ):
            raise ValueError(
                "unique mask fragments with valid exact bounds are required"
            )
        seen.add(cell.identity)
    total = sum((c.area for c in cells), Fraction())
    if total == 0:
        raise ValueError("the fixed land mask must have positive area")
    return total


def national_enclosure(cells: tuple[Cell, ...]) -> tuple[Fraction, Fraction]:
    """Outward bounds for a fixed-area mean; errors must be independently justified."""
    total = _mask(cells)
    low = (
        sum(
            (
                c.area * max(Fraction(), c.lower - c.rounding - c.numerical_error)
                for c in cells
            ),
            Fraction(),
        )
        / total
    )
    high = (
        sum(
            (
                c.area * min(Fraction(1), c.upper + c.rounding + c.numerical_error)
                for c in cells
            ),
            Fraction(),
        )
        / total
    )
    return low, high


def compare_summary(
    cells: tuple[Cell, ...],
    atlas_target: Target,
    summary_target: Target,
    value: Fraction,
) -> str:
    """Check numerical containment only for identical scientific targets."""
    _target(atlas_target)
    _target(summary_target)
    if atlas_target != summary_target:
        return "incompatible-target"
    if type(value) is not Fraction:
        raise ValueError("national summary must be exact")
    low, high = national_enclosure(cells)
    return "within-enclosure" if low <= value <= high else "outside-enclosure"


def _constraints(
    cells: tuple[Cell, ...], target: Target, constraints: tuple[Constraint, ...]
) -> None:
    _mask(cells)
    _target(target)
    if not isinstance(constraints, tuple):
        raise ValueError("a retained constraint tuple is required")
    constraint_names: set[str] = set()
    for constraint in constraints:
        if (
            not isinstance(constraint, Constraint)
            or not _name(constraint.identity)
            or constraint.identity in constraint_names
            or constraint.cells != tuple(c.identity for c in cells)
            or not isinstance(constraint.weights, tuple)
            or len(constraint.weights) != len(cells)
            or any(type(w) is not Fraction or w < 0 for w in constraint.weights)
            or any(
                c.area == 0 and w != 0
                for c, w in zip(cells, constraint.weights, strict=True)
            )
            or sum(constraint.weights, Fraction()) <= 0
            or type(constraint.lower) is not Fraction
            or type(constraint.upper) is not Fraction
            or constraint.lower > constraint.upper
        ):
            raise ValueError(
                "valid named constraints with positive support are required"
            )
        _target(constraint.target)
        if constraint.target != target:
            raise ValueError("constraint target is incompatible with the field")
        constraint_names.add(constraint.identity)


def global_conflict(
    cells: tuple[Cell, ...],
    target: Target,
    constraints: tuple[Constraint, ...],
    multipliers: tuple[Fraction, ...],
) -> bool:
    """Check a rational linear contradiction over all fields, not a sample grid.

    Positive multipliers select upper bounds, negative multipliers lower bounds.
    Zero combined field coefficient and a strictly negative bound prove 0≤b<0.
    False means this witness does not establish conflict.
    """
    _constraints(cells, target, constraints)
    if (
        not constraints
        or not isinstance(multipliers, tuple)
        or len(multipliers) != len(constraints)
        or any(type(m) is not Fraction for m in multipliers)
    ):
        raise ValueError("one exact multiplier per nonempty constraint is required")
    coefficients = tuple(
        sum(
            (
                m * c.weights[i] / sum(c.weights, Fraction())
                for c, m in zip(constraints, multipliers, strict=True)
            ),
            Fraction(),
        )
        for i in range(len(cells))
    )
    bound = sum(
        (
            m * (c.upper if m >= 0 else c.lower)
            for c, m in zip(constraints, multipliers, strict=True)
        ),
        Fraction(),
    )
    return all(x == 0 for x in coefficients) and bound < 0


def common_fields(
    cells: tuple[Cell, ...],
    target: Target,
    fields: tuple[Field, ...],
    constraints: tuple[Constraint, ...],
) -> tuple[tuple[str, ...], tuple[tuple[str, tuple[str, ...]], ...]]:
    """Exhaust a declared complete finite field family with joint constraints.

    Constraint weights are nonnegative linear response weights; their ordered
    axes must match the mask, but regional weight vectors may overlap. They are
    normalized by their own positive sums. An empty feasible result is a
    certificate only for the declared finite family, not for a continuous box.
    """
    _constraints(cells, target, constraints)
    if not isinstance(fields, tuple) or not fields:
        raise ValueError("a nonempty retained field family is required")
    field_names: set[str] = set()
    accepted: list[str] = []
    rejected: list[tuple[str, tuple[str, ...]]] = []
    for field in fields:
        if (
            not isinstance(field, Field)
            or not _name(field.identity)
            or field.identity in field_names
            or field.cells != tuple(c.identity for c in cells)
            or not isinstance(field.values, tuple)
            or len(field.values) != len(cells)
            or any(type(v) is not Fraction or not 0 <= v <= 1 for v in field.values)
        ):
            raise ValueError("unique exact fields must match the fixed mask axes")
        field_names.add(field.identity)
        reasons = [
            f"mask:{c.identity}"
            for c, v in zip(cells, field.values, strict=True)
            if not max(Fraction(), c.lower - c.rounding - c.numerical_error)
            <= v
            <= min(Fraction(1), c.upper + c.rounding + c.numerical_error)
        ]
        for constraint in constraints:
            total = sum(constraint.weights, Fraction())
            value = (
                sum(
                    (
                        w * v
                        for w, v in zip(constraint.weights, field.values, strict=True)
                    ),
                    Fraction(),
                )
                / total
            )
            if not constraint.lower <= value <= constraint.upper:
                reasons.append(constraint.identity)
        if reasons:
            rejected.append((field.identity, tuple(reasons)))
        else:
            accepted.append(field.identity)
    return tuple(accepted), tuple(rejected)
