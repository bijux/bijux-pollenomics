"""Check exact lower certificates over finite branches and continuous cells."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise


@dataclass(frozen=True, slots=True)
class Range:
    """A nonempty closed rational interval."""

    lo: Fraction
    hi: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.lo) is not Fraction
            or type(self.hi) is not Fraction
            or self.lo > self.hi
        ):
            raise ValueError("A nonempty exact rational interval is required")


@dataclass(frozen=True, slots=True)
class Constraint:
    """Require slope * x + intercept to lie in the allowed interval."""

    slope: Fraction
    intercept: Fraction
    allowed: Range


@dataclass(frozen=True, slots=True)
class Branch:
    """A fixed branch with one continuous parameter and a squared affine cost."""

    name: str
    domain: Range
    slope: Fraction
    intercept: Fraction
    constraints: tuple[Constraint, ...]


@dataclass(frozen=True, slots=True)
class Cell:
    """A domain cell with either a lower bound or one infeasible constraint."""

    domain: Range
    lower: Fraction | None = None
    exclusion: int | None = None


def _image(domain: Range, slope: Fraction, intercept: Fraction) -> Range:
    a, b = slope * domain.lo + intercept, slope * domain.hi + intercept
    return Range(min(a, b), max(a, b))


def _minimum_square(image: Range) -> Fraction:
    if image.lo <= 0 <= image.hi:
        return Fraction(0)
    return min(image.lo**2, image.hi**2)


def verify_bounds(
    branches: tuple[Branch, ...],
    certificate: dict[str, tuple[Cell, ...]],
) -> dict[str, Fraction | None]:
    """Check complete branch coverage and return each branch's lower bound.

    None means every cell has an independently checkable exclusion. A numeric
    bound does not assert a feasible state; unresolved cells remain admitted.
    """
    names = [branch.name for branch in branches]
    if (
        not names
        or any(not name for name in names)
        or len(set(names)) != len(names)
        or set(certificate) != set(names)
    ):
        raise ValueError("Every uniquely named admitted branch must be covered")
    result: dict[str, Fraction | None] = {}
    for branch in branches:
        if any(
            type(value) is not Fraction for value in (branch.slope, branch.intercept)
        ) or any(
            type(value) is not Fraction
            for c in branch.constraints
            for value in (c.slope, c.intercept)
        ):
            raise ValueError("Coefficients must be exact rationals")
        cells = certificate[branch.name]
        if (
            not cells
            or cells[0].domain.lo != branch.domain.lo
            or cells[-1].domain.hi != branch.domain.hi
            or any(a.domain.hi != b.domain.lo for a, b in pairwise(cells))
        ):
            raise ValueError("Cells must cover the complete domain without gaps")
        bounds = []
        for cell in cells:
            if cell.domain.lo < branch.domain.lo or cell.domain.hi > branch.domain.hi:
                raise ValueError("A cell lies outside its branch domain")
            if (cell.lower is None) == (cell.exclusion is None):
                raise ValueError("Each cell needs exactly one bound or exclusion")
            if cell.exclusion is not None:
                if type(cell.exclusion) is not int or not 0 <= cell.exclusion < len(
                    branch.constraints
                ):
                    raise ValueError("Unknown exclusion constraint")
                c = branch.constraints[cell.exclusion]
                image = _image(cell.domain, c.slope, c.intercept)
                if not (image.hi < c.allowed.lo or image.lo > c.allowed.hi):
                    raise ValueError("The stated constraint does not exclude this cell")
            else:
                bound = cell.lower
                if (
                    type(bound) is not Fraction
                    or bound < 0
                    or bound
                    > _minimum_square(
                        _image(cell.domain, branch.slope, branch.intercept)
                    )
                ):
                    raise ValueError("The cell lower bound is not certified")
                bounds.append(bound)
        result[branch.name] = min(bounds) if bounds else None
    return result
