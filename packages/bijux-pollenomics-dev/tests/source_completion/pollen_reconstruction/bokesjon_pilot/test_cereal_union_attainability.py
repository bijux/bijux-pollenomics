"""Exact controls for the conditional, owner-scoped union construction."""

from pathlib import Path

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_sedge_review,
)


def witnesses(first: int, second: int, union: int) -> tuple[set[int], set[int]]:
    if min(first, second) < 0 or not max(first, second) <= union <= first + second:
        raise ValueError("Union is outside the conditional bounds")
    overlap = first + second - union
    return set(range(first)), set(range(first - overlap, first - overlap + second))


def test_every_small_count_has_a_distinct_finite_witness() -> None:
    for first in range(7):
        for second in range(7):
            for union in range(max(first, second), first + second + 1):
                left, right = witnesses(first, second, union)
                assert len(left) == first and len(right) == second
                assert len(left | right) == union
                assert len(left & right) == first + second - union


def test_retained_complete_rows_admit_every_reported_count() -> None:
    result = read_sedge_review(Path.cwd())
    assert (
        result["source_sha256"]
        == "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc"
    )
    complete = []
    for row in result["samples"]:
        first = row["cereal_undifferentiated"]["count"]
        second = row["cereal_type"]["count"]
        if first is not None and second is not None:
            complete.append((first, second))
            bounds = row["cereal_union_bounds"]
            for union in range(bounds["lower"], bounds["upper"] + 1):
                left, right = witnesses(first, second, union)
                assert len(left | right) == union
    assert complete == [(1, 6), (2, 6)]


def test_forgetting_disjoint_owners_can_weaken_the_lower_bound() -> None:
    rows = [(2, 0), (0, 2)]
    owner_aware = sum(max(first, second) for first, second in rows)
    pooled = max(sum(first for first, _ in rows), sum(second for _, second in rows))
    assert (owner_aware, pooled) == (4, 2)
