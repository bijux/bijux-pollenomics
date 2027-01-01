"""Exact finite pulse, chronology and sediment-mixing comparison."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Pulse:
    """A nonnegative constant pulse on a half-open calendar interval."""

    start: Fraction
    end: Fraction
    amplitude: Fraction


@dataclass(frozen=True)
class Scenario:
    """A joint pulse history, positive affine chronology and discrete kernel."""

    pulses: tuple[Pulse, ...]
    chronology_scale: Fraction
    kernel: tuple[tuple[Fraction, Fraction], ...]


def profile(scenario: Scenario, depths: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    """Evaluate sampled response under the one stated joint scenario."""
    if (
        not isinstance(scenario, Scenario)
        or not depths
        or any(not isinstance(d, Fraction) or not 0 <= d <= 4 for d in depths)
        or not isinstance(scenario.chronology_scale, Fraction)
        or scenario.chronology_scale <= 0
        or not scenario.pulses
        or any(
            not isinstance(p, Pulse)
            or any(not isinstance(x, Fraction) for x in (p.start, p.end, p.amplitude))
            or not 0 <= p.start < p.end <= 4
            or p.amplitude < 0
            for p in scenario.pulses
        )
        or not scenario.kernel
        or any(
            not isinstance(delay, Fraction)
            or not isinstance(weight, Fraction)
            or delay < 0
            or weight < 0
            for delay, weight in scenario.kernel
        )
        or sum((weight for _, weight in scenario.kernel), Fraction(0)) != 1
    ):
        raise ValueError(
            "qualified finite pulses, monotone chronology, samples and kernel required"
        )
    return tuple(
        sum(
            (
                weight
                * sum(
                    (
                        p.amplitude
                        for p in scenario.pulses
                        if p.start <= scenario.chronology_scale * d - delay < p.end
                    ),
                    Fraction(0),
                )
                for delay, weight in scenario.kernel
            ),
            Fraction(0),
        )
        for d in depths
    )


def separation(
    one: tuple[Scenario, ...], two: tuple[Scenario, ...], depths: tuple[Fraction, ...]
) -> Fraction:
    """Minimize L∞ distance over nonempty finite joint scenario families."""
    if not one or not two:
        raise ValueError("both scenario families must be nonempty")
    first = tuple(profile(s, depths) for s in one)
    second = tuple(profile(s, depths) for s in two)
    return min(
        max(abs(a - b) for a, b in zip(x, y, strict=True))
        for x in first
        for y in second
    )


def minimum_detectable_duration(
    null: tuple[Scenario, ...],
    alternatives: tuple[Scenario, ...],
    depths: tuple[Fraction, ...],
    epsilon: Fraction,
) -> tuple[Fraction, int] | None:
    """Find shortest individually separated pulse in an enumerated candidate set."""
    if not null or not alternatives or not isinstance(epsilon, Fraction) or epsilon < 0:
        raise ValueError("nonempty families and nonnegative exact error required")
    for state in (*null, *alternatives):
        profile(state, depths)
    if any(len(s.pulses) != 1 for s in alternatives):
        raise ValueError("each duration candidate must contain one declared pulse")
    admitted = tuple(
        (s.pulses[0].end - s.pulses[0].start, i)
        for i, s in enumerate(alternatives)
        if separation(null, (s,), depths) > 2 * epsilon
    )
    return min(admitted) if admitted else None
