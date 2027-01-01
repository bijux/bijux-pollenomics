"""Exact evidence bounds for a finite partition with certified integrals."""

from dataclasses import dataclass
from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


@dataclass(frozen=True, slots=True)
class Cell:
    """Prior mass and conditional likelihood integral on one measurable cell.

    The bounds must be certified by the caller and cover all of the cell.
    """

    mass: Fraction
    likelihood: Interval
    event: bool

    def __post_init__(self) -> None:
        if type(self.mass) is not Fraction or self.mass < 0:
            raise ValueError("Prior mass must be a nonnegative rational")
        if self.likelihood.lower < 0 or type(self.event) is not bool:
            raise ValueError(
                "Likelihood must be nonnegative and event membership known"
            )


@dataclass(frozen=True, slots=True)
class Evidence:
    """Jointly computed evidence for an event and its complement."""

    event: Interval
    complement: Interval

    @property
    def total(self) -> Interval:
        return Interval(
            self.event.lower + self.complement.lower,
            self.event.upper + self.complement.upper,
        )

    def posterior_event(self) -> Interval:
        """Enclose Z(event)/Z without treating the denominator as independent."""
        if self.total.lower <= 0:
            raise ValueError("A positive lower evidence bound is required")
        return Interval(
            self.event.lower / (self.event.lower + self.complement.upper),
            self.event.upper / (self.event.upper + self.complement.lower),
        )


def finite_evidence(cells: tuple[Cell, ...], *, support_covered: bool) -> Evidence:
    """Integrate a complete finite partition using rational outward bounds."""
    if support_covered is not True:
        raise ValueError("The domain and any tail require a certified bound")
    if not cells or sum((cell.mass for cell in cells), Fraction(0)) != 1:
        raise ValueError("A normalized prior over a nonempty partition is required")

    def integral(event: bool) -> Interval:
        selected = tuple(cell for cell in cells if cell.event is event)
        return Interval(
            sum((cell.mass * cell.likelihood.lower for cell in selected), Fraction(0)),
            sum((cell.mass * cell.likelihood.upper for cell in selected), Fraction(0)),
        )

    return Evidence(integral(True), integral(False))


def bayes_factor(numerator: Interval, denominator: Interval) -> Interval:
    """Enclose an evidence ratio when the denominator is bounded away from zero."""
    if numerator.lower < 0 or denominator.lower <= 0:
        raise ValueError(
            "Evidence must be nonnegative and denominator strictly positive"
        )
    return Interval(
        numerator.lower / denominator.upper, numerator.upper / denominator.lower
    )
