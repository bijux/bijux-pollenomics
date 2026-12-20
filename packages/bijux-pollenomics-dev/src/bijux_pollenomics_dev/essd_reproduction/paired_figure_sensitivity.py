"""Sharp paired absolute-error bounds under an explicit rounded-figure model."""

from __future__ import annotations

from collections.abc import Sequence
import csv
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from .published_figure_comparison import check

_SOURCE = Path("reports/science/vegetation-reference/southern-sweden-figure")
_PINS = {
    "printed-labels.csv": "e7e6f04e4711690421ca4c84af9e1237cbdb3b95554d63a6d81e2a61ff2a3f54",
    "report.json": "7205071dc7bd4b7bdf99c77788583bfbb1ab8699546c9f5acd3e6566da4e7e57",
}


@dataclass(frozen=True)
class Interval:
    """One closed exact percentage-point interval."""

    lo: Fraction
    hi: Fraction

    def __post_init__(self) -> None:
        """Require an ordered and exactly represented percentage interval."""
        if type(self.lo) is not Fraction or type(self.hi) is not Fraction:
            raise ValueError("Bounds must be exact fractions")
        if not 0 <= self.lo <= self.hi <= 100:
            raise ValueError("Percentage bounds must be ordered within 0–100")


@dataclass(frozen=True)
class Witness:
    """One shared observation, two predictions and their signed error difference."""

    observation: Fraction
    first: Fraction
    second: Fraction
    difference: Fraction

    def __post_init__(self) -> None:
        """Require a coherent paired-loss witness on the percentage scale."""
        if any(
            type(value) is not Fraction
            for value in (self.observation, self.first, self.second, self.difference)
        ):
            raise ValueError("Witness values must be exact fractions")
        if not all(
            0 <= value <= 100 for value in (self.observation, self.first, self.second)
        ):
            raise ValueError("Witness percentages must lie within 0–100")
        if self.difference != abs(self.first - self.observation) - abs(
            self.second - self.observation
        ):
            raise ValueError("Witness paired error difference differs")


@dataclass(frozen=True)
class PairedBounds:
    """Attaining sharp lower and upper witnesses for one represented label."""

    lower: Witness
    upper: Witness

    def __post_init__(self) -> None:
        """Require the stated lower witness not to exceed the upper witness."""
        if (
            not isinstance(self.lower, Witness)
            or not isinstance(self.upper, Witness)
            or self.lower.difference > self.upper.difference
        ):
            raise ValueError("Paired witnesses must be ordered")


def _clamp(value: Fraction, interval: Interval) -> Fraction:
    return min(max(value, interval.lo), interval.hi)


def _farthest(value: Fraction, interval: Interval) -> Fraction:
    return max((interval.lo, interval.hi), key=lambda x: (abs(x - value), -x))


def _witness(observation: Fraction, first: Fraction, second: Fraction) -> Witness:
    return Witness(
        observation, first, second, abs(first - observation) - abs(second - observation)
    )


def paired_bounds(
    observation: Interval, first: Interval, second: Interval
) -> PairedBounds:
    """Find sharp bounds with a single shared observation on closed intervals."""
    points = {observation.lo, observation.hi}
    for value in (
        first.lo,
        first.hi,
        second.lo,
        second.hi,
        (first.lo + first.hi) / 2,
        (second.lo + second.hi) / 2,
    ):
        if observation.lo <= value <= observation.hi:
            points.add(value)
    lower = [
        _witness(value, _clamp(value, first), _farthest(value, second))
        for value in sorted(points)
    ]
    upper = [
        _witness(value, _farthest(value, first), _clamp(value, second))
        for value in sorted(points)
    ]
    return PairedBounds(
        min(lower, key=lambda item: item.difference),
        max(upper, key=lambda item: item.difference),
    )


def aggregate_bounds(
    rows: Sequence[tuple[Interval, Interval, Interval]], omitted: int
) -> tuple[Fraction, Fraction]:
    """Compute paired bounds and add declared unrestricted omitted labels."""
    if not rows or type(omitted) is not int or omitted < 0:
        raise ValueError(
            "A nonempty paired roster and nonnegative omitted count are required"
        )
    denominator = len(rows) + omitted
    bounds = [
        paired_bounds(observed, first, second) for observed, first, second in rows
    ]
    return (
        (sum((row.lower.difference for row in bounds), Fraction()) - 100 * omitted)
        / denominator,
        (sum((row.upper.difference for row in bounds), Fraction()) + 100 * omitted)
        / denominator,
    )


def _printed_interval(text: str) -> Interval:
    value = Fraction(int(text))
    return Interval(
        max(Fraction(), value - Fraction(1, 2)),
        min(Fraction(100), value + Fraction(1, 2)),
    )


def retained_bounds(repository: Path, *, omitted: int = 0) -> tuple[Fraction, Fraction]:
    """Calculate conditional paired bounds from the pinned retained figure account.

    Each printed value permits the closed half-point envelope. Each omitted
    label has an independently chosen observation and two predictions in
    [0,100]. The omitted count is a caller premise, not an inferred source count.
    """
    bodies = {name: (repository / _SOURCE / name).read_bytes() for name in _PINS}
    if any(
        sha256(bodies[name]).hexdigest() != digest for name, digest in _PINS.items()
    ):
        raise ValueError("Retained figure account differs from its pinned bytes")
    rows = list(csv.DictReader(StringIO(bodies["printed-labels.csv"].decode("utf-8"))))
    report = json.loads(bodies["report.json"])
    check(rows, report)
    represented = [
        (
            _printed_interval(row["observed_vegetation_percent"]),
            _printed_interval(row["reveals_percent"]),
            _printed_interval(row["pollen_percent"]),
        )
        for row in rows
    ]
    return aggregate_bounds(represented, omitted)
