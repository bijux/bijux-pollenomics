"""Exact no-hiatus Bacon physical-rate chart and its represented age image."""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SectionGeometry:
    """The represented native depth grid and the exact protocol identity."""

    depth_top_cm: Fraction
    section_width_cm: Fraction
    sections: int
    depth_bottom_cm: Fraction
    protocol_sha256: str


def retained_geometry(repository: Path) -> SectionGeometry:
    """Bind the supported section chart to the declared physical-rate source."""
    raw = (
        repository
        / "reports/science/chronology/abborrtjarnen-bacon/physical-rate-protocol.json"
    ).read_bytes()
    protocol = json.loads(raw)
    model = protocol["model"]
    if (
        protocol["profile"] != "declared-abbo-fixed-transition-physical-rate"
        or any(model[branch] for branch in ("hiatuses", "slumps", "boundaries"))
        or model["branch_scope"].find("Plum branch") < 0
    ):
        raise ValueError("No-hiatus physical-rate source geometry required")
    geometry = model["native_geometry"]
    top = Fraction(geometry["top_depth_cm"])
    bottom = Fraction(geometry["bottom_depth_cm"])
    width = Fraction(geometry["section_thickness_cm"])
    count = geometry["sections"]
    if (
        type(count) is not int
        or count <= 0
        or width <= 0
        or bottom != top + count * width
    ):
        raise ValueError("Native endpoints and section raster disagree")
    return SectionGeometry(top, width, count, bottom, hashlib.sha256(raw).hexdigest())


def innovations_to_rates(
    innovations: tuple[Fraction, ...], memory: Fraction
) -> tuple[Fraction, ...]:
    """Backward convex recurrence, with the last innovation as terminal rate."""
    if (
        type(memory) is not Fraction
        or not 0 < memory < 1
        or not innovations
        or any(type(x) is not Fraction or x <= 0 for x in innovations)
    ):
        raise ValueError(
            "Positive innovations and memory strictly between zero and one required"
        )
    reversed_rates = [innovations[-1]]
    for alpha in reversed(innovations[:-1]):
        reversed_rates.append(memory * reversed_rates[-1] + (1 - memory) * alpha)
    return tuple(reversed(reversed_rates))


def rates_to_innovations(
    rates: tuple[Fraction, ...], memory: Fraction
) -> tuple[Fraction, ...]:
    """Invert the chart on x[j] > memory*x[j+1] and a positive terminal rate."""
    if (
        type(memory) is not Fraction
        or not 0 < memory < 1
        or not rates
        or any(type(rate) is not Fraction for rate in rates)
        or rates[-1] <= 0
    ):
        raise ValueError(
            "Positive terminal rate and memory strictly between zero and one required"
        )
    residuals = tuple(
        a - memory * b for a, b in zip(rates[:-1], rates[1:], strict=True)
    )
    if any(x <= 0 for x in residuals):
        raise ValueError("Rates fall outside the positive innovation cone")
    return tuple(x / (1 - memory) for x in residuals) + rates[-1:]


def integrate(
    top_age: Fraction,
    rates: tuple[Fraction, ...],
    top_depth: Fraction,
    width: Fraction,
    depths: tuple[Fraction, ...],
) -> tuple[Fraction, ...]:
    """Integrate positive rates over clipped section lengths on named depths."""
    if (
        type(top_age) is not Fraction
        or type(top_depth) is not Fraction
        or type(width) is not Fraction
        or not rates
        or width <= 0
        or any(type(rate) is not Fraction or rate <= 0 for rate in rates)
        or any(type(depth) is not Fraction for depth in depths)
    ):
        raise ValueError("Positive rates and section thickness required")
    if any(
        not top_depth <= depth <= top_depth + len(rates) * width for depth in depths
    ):
        raise ValueError("Physical age requested outside the declared section grid")
    return tuple(
        top_age
        + sum(
            (
                rate * min(width, max(Fraction(), depth - top_depth - i * width))
                for i, rate in enumerate(rates)
            ),
            Fraction(),
        )
        for depth in depths
    )
