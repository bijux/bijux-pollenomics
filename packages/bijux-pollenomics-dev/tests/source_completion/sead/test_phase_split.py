"""Check minimum joint withdrawals and source-bound no-split results."""

from itertools import combinations
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead.phase_split import (
    check_phase_splits,
    minimum_phase_split,
)
from bijux_pollenomics_dev.source_completion.sead.site_support import site_support
from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    _check_interval_batch,
    _ticks,
    retained,
)


def test_minimum_matches_all_withdrawals_and_requires_two_surviving_flanks() -> None:
    claims = (Claim("a", 1, 2), Claim("b", 2, 4), Claim("c", 4, 5))
    support = _ticks(claims)
    split = minimum_phase_split(support, 1, 5)
    assert split is not None
    assert (
        split.removed_claim_ids,
        split.left_year_bp,
        split.missing_year_bp,
        split.right_year_bp,
    ) == (("b",), 1, 3, 4)
    possible = []
    for count in range(len(claims) + 1):
        for removed in combinations((claim.identity for claim in claims), count):
            remaining = {tick for tick, ids in support.items() if ids - set(removed)}
            if any(
                a < tick < b and tick not in remaining
                for a in remaining
                for b in remaining
                for tick in range(1, 6)
            ):
                possible.append(count)
    assert min(possible) == len(split.removed_claim_ids)
    endpoint_only = _ticks((Claim("a", 1, 5), Claim("b", 5, 7)))
    assert minimum_phase_split(endpoint_only, 1, 7) is None


def test_invalid_phase_and_roster_are_refused_before_checker_execution() -> None:
    absent = Path("absent")
    claims = (Claim("a", 1, 3),)
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_phase_splits([], absent)
    with pytest.raises(ValueError, match="source claim roster"):
        check_phase_splits([(claims, {1: {"a"}}, [(1, 3)])], absent)
    with pytest.raises(ValueError, match="Phase inventory"):
        check_phase_splits([(claims, _ticks(claims), [(1, 2)])], absent)
    with pytest.raises(ValueError, match="maximal"):
        minimum_phase_split(_ticks(claims), 1, 2)
    with pytest.raises(ValueError, match="fully supported"):
        minimum_phase_split({1: {"a"}, 3: {"b"}}, 1, 3)


def test_checked_retained_phase_splits() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_PHASE_SPLIT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD phase split checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, split_checker=checker)
    splits = result["phase_splits"]
    assert result["eligible_claim_count"] == 13170
    assert len(splits) == 2069
    assert sum(len(site) for site in splits.values()) == 1822
    assert sum(item is not None for site in splits.values() for item in site) == 252
    for source_id, phase, count in (("3830", (170, 176), 2), ("4098", (215, 565), 1)):
        site = next(
            site
            for site, name in result["site_source_ids"].items()
            if name == source_id
        )
        index = result["sites"][site]["phases"].index(phase)
        split = splits[site][index]
        assert split is not None and len(split.removed_claim_ids) == count
    account = site_support(root, "3830", split_checker=checker)
    row = next(
        row for row in account["minimum_phase_splits"] if row["phase_bp"] == (170, 176)
    )
    assert row["minimum_claim_count"] == 2
    assert row["status"] == "split_possible"
    assert "not a hiatus" in row["scope"]
    roster = [(0, (1, 2)), (1, (2, 4)), (2, (4, 5))]
    base = {
        "lo": 1,
        "hi": 5,
        "hasSplit": True,
        "best": 0,
        "left": 1,
        "missing": 3,
        "right": 5,
    }
    for target in (base, {**base, "hasSplit": False}):
        with pytest.raises(ValueError, match="checker refused"):
            _check_interval_batch(
                [{"roster": roster, "phases": [(1, 5)], "targets": [target]}],
                checker,
                "checker refused",
            )
