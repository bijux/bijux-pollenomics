"""Check represented species chronology intersections with the Lean checker."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from itertools import combinations
from pathlib import Path
from typing import Literal

from bijux_pollenomics.adna.domain.models import AdnaLocalitySummary
from bijux_pollenomics.analysis.propagation.candidates.common_support import (
    CommonSupport,
    SampleSupport,
    _intersect,
    common_chronology_support,
)

from ..sead.temporal_support import _check_interval_batch


def checked_common_chronology_support(
    localities: Sequence[AdnaLocalitySummary],
    *,
    expected_supports: tuple[SampleSupport, ...],
    checker: Path,
) -> tuple[CommonSupport, Literal["complete", "partial", "no_comparisons"]]:
    """Check actual intersections against a caller-held source-owner snapshot.

    The caller must authenticate the expected snapshot. Lean checks integer
    interval intersections, not source identity or the Python decoding path.
    """
    localities = tuple(localities)
    result = common_chronology_support(localities)
    if result.supports != expected_supports:
        raise ValueError("Represented sample owners or intervals differ from snapshot")
    if result.species != tuple(sorted({row.species_latin_name for row in localities})):
        raise ValueError("Represented species roster differs")
    families: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for row in result.supports:
        families[row.species].append((row.younger_bp, row.older_bp))
    missing = tuple(name for name in result.species if not families[name])
    if result.unsupported_species != missing or (result.common is None) != bool(
        missing
    ):
        raise ValueError("Represented missing-support status differs")
    requests: list[dict[str, object]] = []
    for (left, right), (actual_left, actual_right, reported) in zip(
        combinations(result.species, 2), result.pairwise, strict=True
    ):
        if (left, right) != (actual_left, actual_right):
            raise ValueError("Reported species roster differs")
        if not families[left] or not families[right]:
            if reported is not None:
                raise ValueError("Unsupported species comparison must be unresolved")
            continue
        if reported is None:
            raise ValueError("Represented pairwise comparison is missing")
        requests.append(
            {"left": families[left], "right": families[right], "reported": reported}
        )
    if result.common is not None:
        current = tuple(families[result.species[0]])
        for index, name in enumerate(result.species[1:]):
            computed = _intersect(current, families[name])
            reported = result.common if index == len(result.species) - 2 else computed
            requests.append(
                {"left": current, "right": families[name], "reported": reported}
            )
            current = computed
    elif not result.unsupported_species:
        raise ValueError("Represented common support is missing")
    if requests:
        _check_interval_batch(
            requests, checker, "Common chronology checker refused intersection"
        )
    status: Literal["complete", "partial", "no_comparisons"] = (
        "complete"
        if result.common is not None
        else "partial"
        if requests
        else "no_comparisons"
    )
    return result, status
