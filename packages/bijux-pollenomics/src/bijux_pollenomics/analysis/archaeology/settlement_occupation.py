"""Exact occupation bounds over declared joint identity and chronology scenarios."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Phase:
    """One source record assigned to a site and a continuous occupation segment.

    Times are calendar years on an increasing axis. The dated support is a
    containing interval; it is not assumed to be continuously occupied.
    """

    record: str
    site: str
    earliest: Fraction
    latest: Fraction
    start: Fraction
    stop: Fraction


@dataclass(frozen=True)
class Scenario:
    """A complete identity partition and set of phase assignments."""

    name: str
    phases: tuple[Phase, ...]


@dataclass(frozen=True)
class OccupationResult:
    """Sharp extrema over feasible supplied scenarios and rejected identities."""

    concurrent: tuple[int, int]
    peak: tuple[int, int]
    site_time: tuple[Fraction, Fraction]
    new_sites: tuple[int, int]
    witnesses: tuple[tuple[str, ...], ...]
    rejected: tuple[str, ...]


def _name(value: object) -> bool:
    return type(value) is str and bool(value) and value == value.strip()


def occupation_bounds(
    scenarios: tuple[Scenario, ...],
    *,
    century: tuple[Fraction, Fraction],
    instant: Fraction,
) -> OccupationResult:
    """Enumerate fixed-time, site-time and first-occupation bounds.

    Intervals are half-open [start, stop); zero duration contributes no
    occupation. Each scenario represents the same complete record roster and
    complete observed history, including phases before the target period.
    """
    if (
        not isinstance(scenarios, tuple)
        or not scenarios
        or any(not isinstance(s, Scenario) for s in scenarios)
        or not isinstance(century, tuple)
        or len(century) != 2
        or any(type(t) is not Fraction for t in (*century, instant))
        or century[0] >= century[1]
        or not century[0] <= instant < century[1]
    ):
        raise ValueError(
            "finite scenarios, ordered period and in-period instant required"
        )
    if any(not _name(s.name) for s in scenarios) or len(
        {s.name for s in scenarios}
    ) != len(scenarios):
        raise ValueError("unique canonical scenario names required")
    roster: dict[str, tuple[Fraction, Fraction]] | None = None
    values: list[tuple[str, int, int, Fraction, int]] = []
    rejected: list[str] = []
    for scenario in scenarios:
        if (
            not isinstance(scenario.phases, tuple)
            or not scenario.phases
            or any(not isinstance(p, Phase) for p in scenario.phases)
        ):
            raise ValueError("nonempty finite phase rosters required")
        phases = scenario.phases
        if any(
            not _name(p.record)
            or not _name(p.site)
            or any(
                type(t) is not Fraction for t in (p.earliest, p.latest, p.start, p.stop)
            )
            for p in phases
        ):
            raise ValueError("canonical identities and exact times required")
        claims = {p.record: (p.earliest, p.latest) for p in phases}
        if len(claims) != len(phases) or (roster is not None and claims != roster):
            raise ValueError("each scenario must retain the same dated source records")
        roster = claims
        if any(
            not p.earliest < p.latest or not p.earliest <= p.start <= p.stop <= p.latest
            for p in phases
        ):
            rejected.append(scenario.name)
            continue
        active = tuple(p for p in phases if p.start < p.stop)
        if any(
            a.site == b.site and max(a.start, b.start) < min(a.stop, b.stop)
            for i, a in enumerate(active)
            for b in active[i + 1 :]
        ):
            rejected.append(scenario.name)
            continue
        simultaneous = len({p.site for p in active if p.start <= instant < p.stop})
        event_times = {century[0]} | {
            p.start for p in active if century[0] <= p.start < century[1]
        }
        peak = max(
            len({p.site for p in active if p.start <= t < p.stop}) for t in event_times
        )
        site_time = sum(
            (
                max(Fraction(), min(p.stop, century[1]) - max(p.start, century[0]))
                for p in active
            ),
            Fraction(),
        )
        first = {
            site: min(p.start for p in active if p.site == site)
            for site in {p.site for p in active}
        }
        new_count = sum(century[0] <= start < century[1] for start in first.values())
        values.append((scenario.name, simultaneous, peak, site_time, new_count))
    if not values:
        raise ValueError(
            "no scenario satisfies the declared identity and chronology constraints"
        )
    lower = tuple(min(v[i] for v in values) for i in range(1, 5))
    upper = tuple(max(v[i] for v in values) for i in range(1, 5))
    witnesses = tuple(
        tuple(v[0] for v in values if v[i] == bound)
        for i in range(1, 5)
        for bound in (lower[i - 1], upper[i - 1])
    )
    return OccupationResult(
        (int(lower[0]), int(upper[0])),
        (int(lower[1]), int(upper[1])),
        (Fraction(lower[2]), Fraction(upper[2])),
        (int(lower[3]), int(upper[3])),
        witnesses,
        tuple(rejected),
    )
