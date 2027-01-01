"""Exact finite-cell cultivation footprints under jointly imposed constraints."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import prod


@dataclass(frozen=True, slots=True)
class FootprintWitness:
    """One complete history and its union and intersection areas."""

    history: tuple[tuple[bool, ...], ...]
    union: Fraction
    intersection: Fraction


@dataclass(frozen=True, slots=True)
class FootprintBounds:
    """Exact attained extrema and the complete number of feasible histories."""

    min_union: FootprintWitness
    max_union: FootprintWitness
    min_intersection: FootprintWitness
    max_intersection: FootprintWitness
    feasible_count: int


def bounds(
    areas: tuple[Fraction, ...],
    period_bounds: tuple[tuple[Fraction, Fraction], ...],
    *,
    turnover: tuple[Fraction, ...],
    pairwise: tuple[tuple[int, int, Fraction, Fraction], ...] = (),
    durations: tuple[Fraction, ...] | None = None,
    area_time: tuple[Fraction, Fraction] | None = None,
    allowed_patterns: tuple[tuple[tuple[bool, ...], ...], ...] | None = None,
    max_histories: int = 1_000_000,
) -> FootprintBounds | None:
    """Enumerate a declared finite family, returning None only if infeasible.

    Period rows are represented by indivisible cells, not an atomless domain.
    Each cell's permitted Boolean histories can encode a rotation automaton;
    omitted patterns allow every binary history. A bound on the search space
    prevents an interrupted search from being mistaken for a certificate.
    Areas and durations must use consistent caller-declared units.
    """
    n, t = len(areas), len(period_bounds)
    if not n or not t or any(type(a) is not Fraction or a <= 0 for a in areas):
        raise ValueError("positive rational cell areas and periods are required")
    total = sum(areas, Fraction())
    if any(
        type(lo) is not Fraction
        or type(hi) is not Fraction
        or not 0 <= lo <= hi <= total
        for lo, hi in period_bounds
    ):
        raise ValueError("invalid period bounds")
    if len(turnover) != t - 1 or any(
        type(v) is not Fraction or not 0 <= v <= total for v in turnover
    ):
        raise ValueError(
            "one valid symmetric-difference limit per transition is required"
        )
    if durations is None:
        durations = (Fraction(1),) * t
    if len(durations) != t or any(type(d) is not Fraction or d <= 0 for d in durations):
        raise ValueError("positive rational period durations are required")
    if area_time is not None and (
        len(area_time) != 2
        or any(type(v) is not Fraction for v in area_time)
        or not 0 <= area_time[0] <= area_time[1]
    ):
        raise ValueError("invalid area-time bounds")
    for i, j, lo, hi in pairwise:
        if (
            type(i) is not int
            or type(j) is not int
            or not 0 <= i < j < t
            or type(lo) is not Fraction
            or type(hi) is not Fraction
            or not 0 <= lo <= hi <= total
        ):
            raise ValueError("invalid pairwise overlap bounds")
    if type(max_histories) is not int or max_histories < 1:
        raise ValueError("positive search cap required")
    if allowed_patterns is None:
        # Refuse before materializing an exponentially large pattern universe.
        if n * t >= max_histories.bit_length() or (1 << (n * t)) > max_histories:
            raise ValueError("search cap would prevent an exact certificate")
        patterns = tuple(product((False, True), repeat=t))
        allowed_patterns = (patterns,) * n
    if len(allowed_patterns) != n or any(
        not ps
        or any(
            type(p) is not tuple or len(p) != t or any(type(v) is not bool for v in p)
            for p in ps
        )
        or len(set(ps)) != len(ps)
        for ps in allowed_patterns
    ):
        raise ValueError("each cell requires distinct complete Boolean patterns")
    if prod(map(len, allowed_patterns)) > max_histories:
        raise ValueError("search cap would prevent an exact certificate")
    feasible: list[FootprintWitness] = []
    for cells in product(*allowed_patterns):
        period = tuple(
            sum((a for a, p in zip(areas, cells, strict=True) if p[k]), Fraction())
            for k in range(t)
        )
        if any(
            not lo <= value <= hi
            for value, (lo, hi) in zip(period, period_bounds, strict=True)
        ):
            continue
        if any(
            sum(
                (a for a, p in zip(areas, cells, strict=True) if p[k] != p[k + 1]),
                Fraction(),
            )
            > turnover[k]
            for k in range(t - 1)
        ):
            continue
        if any(
            not lo
            <= sum(
                (a for a, p in zip(areas, cells, strict=True) if p[i] and p[j]),
                Fraction(),
            )
            <= hi
            for i, j, lo, hi in pairwise
        ):
            continue
        integral = sum(
            (v * d for v, d in zip(period, durations, strict=True)), Fraction()
        )
        if area_time is not None and not area_time[0] <= integral <= area_time[1]:
            continue
        union = sum(
            (a for a, p in zip(areas, cells, strict=True) if any(p)), Fraction()
        )
        intersection = sum(
            (a for a, p in zip(areas, cells, strict=True) if all(p)), Fraction()
        )
        history = tuple(tuple(p[k] for p in cells) for k in range(t))
        feasible.append(FootprintWitness(history, union, intersection))
    if not feasible:
        return None
    return FootprintBounds(
        min(feasible, key=lambda x: x.union),
        max(feasible, key=lambda x: x.union),
        min(feasible, key=lambda x: x.intersection),
        max(feasible, key=lambda x: x.intersection),
        len(feasible),
    )
