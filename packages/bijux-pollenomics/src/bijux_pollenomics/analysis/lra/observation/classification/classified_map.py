"""Exact inverse images for ordered, right-closed map classes.

The values describe a declared numerical classification, not a confidence
interval or an ecological conclusion. Bounds may be unbounded, but a map
must declare its numerical domain before color interpretation.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Interval:
    """A nonempty interval with optional infinite endpoints."""

    lower: Fraction | None
    upper: Fraction | None
    lower_closed: bool = False
    upper_closed: bool = False

    def __post_init__(self) -> None:
        if type(self.lower_closed) is not bool or type(self.upper_closed) is not bool:
            raise ValueError("endpoint inclusion flags must be boolean")
        if (
            self.lower is None
            and self.lower_closed
            or self.upper is None
            and self.upper_closed
        ):
            raise ValueError("infinite endpoints cannot be closed")
        if any(
            x is not None and not isinstance(x, Fraction)
            for x in (self.lower, self.upper)
        ):
            raise ValueError("endpoints must be exact fractions")
        if (
            self.lower is not None
            and self.upper is not None
            and (
                self.lower > self.upper
                or (
                    self.lower == self.upper
                    and not (self.lower_closed and self.upper_closed)
                )
            )
        ):
            raise ValueError("the interval must be nonempty")

    def intersection(self, other: Interval) -> Interval | None:
        """Return the exact intersection, preserving endpoint inclusion."""
        lower_options = [
            (x, closed)
            for x, closed in (
                (self.lower, self.lower_closed),
                (other.lower, other.lower_closed),
            )
            if x is not None
        ]
        upper_options = [
            (x, closed)
            for x, closed in (
                (self.upper, self.upper_closed),
                (other.upper, other.upper_closed),
            )
            if x is not None
        ]
        lower = max((x for x, _ in lower_options), default=None)
        upper = min((x for x, _ in upper_options), default=None)
        lower_closed = lower is not None and all(
            closed for x, closed in lower_options if x == lower
        )
        upper_closed = upper is not None and all(
            closed for x, closed in upper_options if x == upper
        )
        if (
            lower is not None
            and upper is not None
            and (
                lower > upper
                or (lower == upper and not (lower_closed and upper_closed))
            )
        ):
            return None
        return Interval(lower, upper, lower_closed, upper_closed)

    @property
    def diameter(self) -> Fraction | None:
        """Return the supremum of pairwise distances; None denotes infinity."""
        if self.lower is None or self.upper is None:
            return None
        return self.upper - self.lower


@dataclass(frozen=True)
class Legend:
    """Ordered percentage classes using the atlas's upper-inclusive rule.

    Bounds must end at 100; values outside [0, 100] are refused by default.
    With explicit clipping, first and last inverse images extend to infinity.
    """

    maxima: tuple[Fraction, ...]
    labels: tuple[str, ...]
    clip: bool = False

    def __post_init__(self) -> None:
        if (
            not self.maxima
            or len(self.labels) != len(self.maxima)
            or len(set(self.labels)) != len(self.labels)
            or any(not isinstance(x, Fraction) or not 0 < x <= 100 for x in self.maxima)
            or any(a >= b for a, b in zip(self.maxima, self.maxima[1:], strict=False))
            or self.maxima[-1] != 100
            or any(
                not isinstance(label, str) or not label.strip() for label in self.labels
            )
            or not isinstance(self.clip, bool)
        ):
            raise ValueError(
                "legend requires distinct labels and increasing maxima ending at 100"
            )

    def inverse_images(self) -> tuple[Interval, ...]:
        """Return each class's complete input inverse image."""
        result = []
        for index, maximum in enumerate(self.maxima):
            lower: Fraction | None = self.maxima[index - 1] if index else Fraction(0)
            upper: Fraction | None = maximum
            lower_closed = index == 0
            upper_closed = True
            if self.clip and index == 0:
                lower, lower_closed = None, False
            if self.clip and index == len(self.maxima) - 1:
                upper, upper_closed = None, False
            result.append(Interval(lower, upper, lower_closed, upper_closed))
        return tuple(result)

    def compatible(self, admissible: Interval) -> tuple[str, ...]:
        """List compatible classes, refusing unsupported portions of the set."""
        if (
            not self.clip
            and admissible.intersection(
                Interval(Fraction(0), Fraction(100), True, True)
            )
            != admissible
        ):
            raise ValueError("uncertainty set lies outside the declared map domain")
        return tuple(
            label
            for label, interval in zip(self.labels, self.inverse_images(), strict=True)
            if interval.intersection(admissible) is not None
        )

    def unique_class(self, admissible: Interval) -> str | None:
        """Return the sole class containing a valid set, otherwise unresolved."""
        matches = self.compatible(admissible)
        return matches[0] if len(matches) == 1 else None

    def classify(self, value: Fraction | None) -> str | None:
        """Return a class for an exact value; missing values remain missing."""
        if value is None:
            return None
        if not isinstance(value, Fraction):
            raise ValueError("value must be an exact fraction or missing")
        classes = self.compatible(Interval(value, value, True, True))
        if not classes:
            raise ValueError("value lies outside the declared map domain")
        return classes[0]
