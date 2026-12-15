"""Verify necessary and optional source claims in minimum support covers."""

from dataclasses import replace
from itertools import combinations, combinations_with_replacement
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead.claim_cover import ClaimCover
from bijux_pollenomics_dev.source_completion.sead.cover_necessity import (
    check_cover_necessity,
    cover_necessity,
    retained_site_cover_necessity,
)
from bijux_pollenomics_dev.source_completion.sead.temporal_support import Claim


def test_necessity_distinguishes_cardinality_from_exclusive_support() -> None:
    claims = (Claim("a", 0, 3), Claim("b", 0, 1), Claim("c", 2, 3))
    baseline, decisions = cover_necessity(claims)
    assert [claim.identity for claim in baseline.selected] == ["a"]
    assert [
        (item.identity, item.required, item.uncovered_tick) for item in decisions
    ] == [
        ("a", True, None),
        ("b", False, None),
        ("c", False, None),
    ]
    assert len(decisions[0].alternative.selected) == 2
    coextensive = (Claim("a", 1, 3), Claim("b", 1, 3))
    assert not any(item.required for item in cover_necessity(coextensive)[1])
    assert cover_necessity(())[1] == ()
    with pytest.raises(ValueError, match="Distinct claims"):
        cover_necessity((Claim("a", 1, 3), Claim("a", 2, 4)))


def test_necessity_matches_every_small_minimum_cover() -> None:
    intervals = [(lo, hi) for lo in range(4) for hi in range(lo, 4)]
    families = 0
    for size in range(1, 6):
        for family in combinations_with_replacement(intervals, size):
            claims = tuple(Claim(str(i), lo, hi) for i, (lo, hi) in enumerate(family))
            support = {
                tick for claim in claims for tick in range(claim.start, claim.end + 1)
            }
            for count in range(size + 1):
                covers = [
                    subset
                    for subset in combinations(claims, count)
                    if {
                        tick
                        for claim in subset
                        for tick in range(claim.start, claim.end + 1)
                    }
                    == support
                ]
                if covers:
                    break
            baseline, decisions = cover_necessity(claims)
            assert len(baseline.selected) == count
            assert [item.required for item in decisions] == [
                all(claim in cover for cover in covers) for claim in claims
            ]
            families += 1
    assert families == 3002


def test_checked_retained_cover_necessity() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_COVER_NECESSITY_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD cover necessity checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    account = retained_site_cover_necessity(root, "4064", checker)
    assert account["checker_result"] == "accepted"
    assert account["claim_count"] == 27
    assert account["minimum_cover_count"] == 8
    decisions = account["decisions"]
    assert isinstance(decisions, list)
    required = [item for item in decisions if item["required"]]
    assert len(required) == 2
    cardinality = [
        item for item in required if item["reason"] == "larger_minimum_cover"
    ]
    assert len(cardinality) == 1
    assert cardinality[0]["claim_id"].endswith(":dating_range:116")
    assert cardinality[0]["uncovered_year_bp"] is None
    assert cardinality[0]["alternative_cover_count"] == 9

    claims = (Claim("a", 0, 3), Claim("b", 0, 1), Claim("c", 2, 3))
    baseline, decisions = cover_necessity(claims)
    check_cover_necessity(claims, baseline, decisions, checker)
    forged = (replace(decisions[0], required=False), *decisions[1:])
    with pytest.raises(ValueError, match="checker refused"):
        check_cover_necessity(claims, baseline, forged, checker)
    forged_optional = (
        decisions[0],
        replace(decisions[1], uncovered_tick=0),
        decisions[2],
    )
    with pytest.raises(ValueError, match="Optional claim"):
        check_cover_necessity(claims, baseline, forged_optional, checker)
    forged = (replace(decisions[0], uncovered_tick=0), *decisions[1:])
    with pytest.raises(ValueError, match="checker refused"):
        check_cover_necessity(claims, baseline, forged, checker)
    with pytest.raises(ValueError, match="source claim identities"):
        check_cover_necessity(claims, baseline, decisions[:-1], checker)
    with pytest.raises(ValueError, match="Empty source"):
        check_cover_necessity((), ClaimCover((), (), ((0, 0),)), (), checker)
    empty = retained_site_cover_necessity(root, "6468", checker)
    assert empty["checker_result"] == "no_claims"
    assert empty["minimum_cover_count"] == 0 and empty["decisions"] == []
    with pytest.raises(ValueError, match="missing or ambiguous"):
        retained_site_cover_necessity(root, "missing", checker)
