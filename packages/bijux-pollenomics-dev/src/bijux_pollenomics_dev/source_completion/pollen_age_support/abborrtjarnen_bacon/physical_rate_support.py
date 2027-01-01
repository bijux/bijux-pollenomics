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
    innovations: tuple[Fraction | int, ...], memory: Fraction | int
) -> tuple[Fraction, ...]:
    """Backward convex recurrence, with the last innovation as terminal rate."""
    if (
        type(memory) not in (int, Fraction)
        or not 0 < memory < 1
        or not innovations
        or any(type(x) not in (int, Fraction) or x <= 0 for x in innovations)
    ):
        raise ValueError(
            "Positive innovations and memory strictly between zero and one required"
        )
    exact_innovations = tuple(Fraction(value) for value in innovations)
    exact_memory = Fraction(memory)
    reversed_rates = [exact_innovations[-1]]
    for alpha in reversed(exact_innovations[:-1]):
        reversed_rates.append(
            exact_memory * reversed_rates[-1] + (1 - exact_memory) * alpha
        )
    return tuple(reversed(reversed_rates))


def rates_to_innovations(
    rates: tuple[Fraction | int, ...], memory: Fraction | int
) -> tuple[Fraction, ...]:
    """Invert the chart on x[j] > memory*x[j+1] and a positive terminal rate."""
    if (
        type(memory) not in (int, Fraction)
        or not 0 < memory < 1
        or not rates
        or any(type(rate) not in (int, Fraction) for rate in rates)
        or rates[-1] <= 0
    ):
        raise ValueError(
            "Positive terminal rate and memory strictly between zero and one required"
        )
    exact_rates = tuple(Fraction(value) for value in rates)
    exact_memory = Fraction(memory)
    residuals = tuple(
        a - exact_memory * b
        for a, b in zip(exact_rates[:-1], exact_rates[1:], strict=True)
    )
    if any(x <= 0 for x in residuals):
        raise ValueError("Rates fall outside the positive innovation cone")
    return tuple(x / (1 - exact_memory) for x in residuals) + exact_rates[-1:]


def integrate(
    top_age: Fraction | int,
    rates: tuple[Fraction | int, ...],
    top_depth: Fraction | int,
    width: Fraction | int,
    depths: tuple[Fraction | int, ...],
) -> tuple[Fraction, ...]:
    """Integrate positive rates over clipped section lengths on named depths."""
    if (
        type(top_age) not in (int, Fraction)
        or type(top_depth) not in (int, Fraction)
        or type(width) not in (int, Fraction)
        or not rates
        or width <= 0
        or any(type(rate) not in (int, Fraction) or rate <= 0 for rate in rates)
        or any(type(depth) not in (int, Fraction) for depth in depths)
    ):
        raise ValueError("Positive rates and section thickness required")
    top_age, top_depth, width = Fraction(top_age), Fraction(top_depth), Fraction(width)
    rates = tuple(Fraction(rate) for rate in rates)
    depths = tuple(Fraction(depth) for depth in depths)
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
