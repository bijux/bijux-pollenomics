"""Finite source-owned radius-class alternatives under a declared threshold."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class RadiusInterval:
    """A source-owned interval of reported or explicitly scenario radii in metres."""

    source: str
    geometry: str
    low_m: Fraction
    high_m: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                type(x) is not str or not x or x != x.strip()
                for x in (self.source, self.geometry)
            )
            or type(self.low_m) is not Fraction
            or type(self.high_m) is not Fraction
            or not 0 < self.low_m <= self.high_m
        ):
            raise ValueError(
                "named source, geometry and positive ordered radius interval required"
            )


@dataclass(frozen=True)
class Threshold:
    """A method-owned threshold explicitly defined as a radius in metres."""

    source: str
    method: str
    radius_m: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                type(x) is not str or not x or x != x.strip()
                for x in (self.source, self.method)
            )
            or type(self.radius_m) is not Fraction
            or self.radius_m <= 0
        ):
            raise ValueError("threshold requires a source, method and positive radius")


@dataclass(frozen=True)
class Classification:
    """Threshold disposition and retained source-specific class alternatives."""

    status: Literal["conditional", "missing_threshold", "missing_geometry"]
    threshold: Threshold | None
    options: tuple[tuple[RadiusInterval, tuple[str, ...]], ...]


def classify(
    rows: tuple[RadiusInterval, ...], threshold: Threshold | None
) -> Classification:
    """Keep radius < threshold as small and radius >= threshold as large.

    This explicit equality convention is a model choice. It must match the
    cited method before interpreting its classes. Alternatives remain separate.
    """
    if any(not isinstance(row, RadiusInterval) for row in rows):
        raise ValueError("every geometry alternative must be a radius interval")
    if threshold is None:
        return Classification(
            "missing_threshold", None, tuple((row, ()) for row in rows)
        )
    if not isinstance(threshold, Threshold):
        raise ValueError("a method-owned radius threshold is required")
    if not rows:
        return Classification("missing_geometry", threshold, ())
    options = tuple(
        (
            row,
            tuple(
                kind
                for admitted, kind in (
                    (row.low_m < threshold.radius_m, "small"),
                    (row.high_m >= threshold.radius_m, "large"),
                )
                if admitted
            ),
        )
        for row in rows
    )
    return Classification("conditional", threshold, options)


def kilometres_to_metres(value: Fraction) -> Fraction:
    """Convert a positive exact radius in kilometres to metres."""
    if type(value) is not Fraction or value <= 0:
        raise ValueError("a positive exact radius is required")
    return value * 1000
