"""Construct joint exact witnesses for a declared grouped bounded simplex."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction

from .classification import GROUPS
from .simplex_intervals import Interval, project_group


def _inside(value: Fraction, bounds: Interval) -> bool:
    return (
        value > bounds.lower or (value == bounds.lower and bounds.lower_closed)
    ) and (value < bounds.upper or (value == bounds.upper and bounds.upper_closed))


def _allocate(
    intervals: Mapping[str, Interval], target: Fraction
) -> dict[str, Fraction]:
    """Interpolate one complete group, retaining declared endpoint openness."""
    if not intervals:
        if target != 0:
            raise ValueError("An empty group can only have zero mass")
        return {}
    lower = sum((item.lower for item in intervals.values()), Fraction())
    upper = sum((item.upper for item in intervals.values()), Fraction())
    if target < lower or target > upper:
        raise ValueError("Group target is outside its component bounds")
    if target == lower and not all(item.lower_closed for item in intervals.values()):
        raise ValueError("Group lower endpoint is not attained")
    if target == upper and not all(item.upper_closed for item in intervals.values()):
        raise ValueError("Group upper endpoint is not attained")
    if lower == upper:
        return {name: item.lower for name, item in intervals.items()}
    fraction = (target - lower) / (upper - lower)
    result = {
        name: item.lower + fraction * (item.upper - item.lower)
        for name, item in intervals.items()
    }
    if sum(result.values(), Fraction()) != target or any(
        not _inside(result[name], item) for name, item in intervals.items()
    ):
        raise ValueError("Constructed group witness is inconsistent")
    return result


def construct_grouped_witness(
    intervals: Mapping[str, Interval],
    groups: Mapping[str, Sequence[str]],
    group_totals: Mapping[str, Fraction],
    total: Fraction,
) -> dict[str, Fraction]:
    """Return one rational allocation, or refuse an unsupported group target.

    Groups must form an exhaustive disjoint partition of the same declared
    component identities. A witness describes only those caller-supplied
    bounds and targets, not source rounding rules or scientific validity.
    """
    if not groups or set(groups) != set(group_totals):
        raise ValueError("Every named group must have exactly one target")
    if any(
        not isinstance(name, str)
        or not name
        or isinstance(members, (str, bytes))
        or any(not isinstance(member, str) or not member for member in members)
        for name, members in groups.items()
    ):
        raise ValueError("Group names and member identities must be nonempty strings")
    if any(type(value) is not Fraction or value < 0 for value in group_totals.values()):
        raise ValueError("Group targets must be nonnegative exact fractions")
    names = [name for members in groups.values() for name in members]
    if len(names) != len(set(names)) or set(names) != set(intervals):
        raise ValueError("Groups must partition the component axis exactly")
    feasibility = project_group(intervals, (), total)
    if feasibility is None:
        raise ValueError("The declared bounded simplex is infeasible")
    if sum(group_totals.values(), Fraction()) != total:
        raise ValueError("Group targets must sum to the declared total")
    result: dict[str, Fraction] = {}
    for name, members in groups.items():
        projection = project_group(intervals, members, total)
        if projection is None or not _inside(group_totals[name], projection):
            raise ValueError("A group target is outside its attainable projection")
        result.update(
            _allocate(
                {member: intervals[member] for member in members}, group_totals[name]
            )
        )
    if sum(result.values(), Fraction()) != total:
        raise ValueError("Constructed grouped witness does not preserve total mass")
    return result


def construct_grouped_cover_witness(
    intervals: Mapping[str, Interval],
    group_totals: Mapping[str, Fraction],
    total: Fraction,
) -> dict[str, Fraction]:
    """Use the maintained grouped-cover classifier's authoritative partition.

    Component intervals and targets are conditional inputs. This exact
    allocation does not establish that conversion to floats preserves them.
    """
    return construct_grouped_witness(intervals, GROUPS, group_totals, total)


def grouped_witness_certificate(
    intervals: Mapping[str, Interval],
    groups: Mapping[str, Sequence[str]],
    group_totals: Mapping[str, Fraction],
    total: Fraction,
    witness: Mapping[str, Fraction],
) -> dict[str, object]:
    """Encode caller-supplied rational cells for the independently built checker.

    The encoded identities are local to this certificate. The checker verifies
    represented values, not the origin or scientific meaning of the inputs.
    """
    from math import lcm

    # Reuse the production validation before constructing a certificate.  The
    # result is deliberately not substituted for the caller's supplied witness.
    construct_grouped_witness(intervals, groups, group_totals, total)
    axis_names = [member for members in groups.values() for member in members]
    if len(groups) > 128 or len(axis_names) > 1024:
        raise ValueError("Certificate exceeds the checker's declared size limits")
    if set(witness) != set(axis_names) or any(
        type(value) is not Fraction or value < 0 for value in witness.values()
    ):
        raise ValueError(
            "Witness must provide one nonnegative exact value per component"
        )
    scale = lcm(
        *(value.denominator for value in [total, *group_totals.values()]),
        *(
            endpoint.denominator
            for bounds in intervals.values()
            for endpoint in (bounds.lower, bounds.upper)
        ),
    )
    identities = {name: index for index, name in enumerate(axis_names)}
    declared: list[dict[str, object]] = []
    witnesses: list[dict[str, object]] = []
    for group_key, (name, members) in enumerate(groups.items()):
        denominator = lcm(
            *((witness[member] * scale).denominator for member in members)
        )
        bounds_list: list[dict[str, object]] = []
        cells: list[dict[str, object]] = []
        for member in members:
            bounds = intervals[member]
            encoded: dict[str, object] = {
                "key": identities[member],
                "lo": int(bounds.lower * scale),
                "hi": int(bounds.upper * scale),
                "lowerClosed": bounds.lower_closed,
                "upperClosed": bounds.upper_closed,
            }
            bounds_list.append(encoded)
            cells.append(
                {**encoded, "value": int(witness[member] * scale * denominator)}
            )
        declared.append(
            {
                "groupKey": group_key,
                "bounds": bounds_list,
                "target": int(group_totals[name] * scale),
            }
        )
        witnesses.append({"denominator": denominator, "cells": cells})
    return {
        "groups": declared,
        "axis": list(range(len(axis_names))),
        "total": int(total * scale),
        "witnesses": witnesses,
    }
