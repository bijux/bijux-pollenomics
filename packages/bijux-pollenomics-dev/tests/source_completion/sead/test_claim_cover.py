"""Check source-claim cover certificates and identity boundaries."""

from itertools import combinations
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead.claim_cover import (
    ClaimCover,
    check_claim_covers,
    minimum_cover,
)
from bijux_pollenomics_dev.source_completion.sead.site_support import site_support
from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    retained,
)


def test_minimum_cover_keeps_distinct_claim_identities_and_gap_witnesses() -> None:
    claims = (Claim("a", 1, 3), Claim("b", 2, 5), Claim("c", 5, 7), Claim("d", 10, 10))
    cover = minimum_cover(claims)
    assert [claim.identity for claim in cover.selected] == ["a", "b", "c", "d"]
    assert cover.witnesses == (1, 4, 6, 10)
    assert cover.phases == ((1, 7), (10, 10))
    assert minimum_cover(()) == ClaimCover((), (), ())
    coextensive = (Claim("later", 1, 3), Claim("earlier", 1, 3))
    assert minimum_cover(coextensive).selected == (coextensive[1],)
    assert minimum_cover(coextensive).witnesses == (1,)
    with pytest.raises(ValueError, match="Distinct claims"):
        minimum_cover((Claim("a", 1, 2), Claim("a", 2, 3)))
    with pytest.raises(ValueError, match="Distinct claims"):
        minimum_cover((Claim("bad", -1, 2),))


def test_minimum_cover_matches_exhaustive_small_interval_families() -> None:
    intervals = [(lo, hi) for lo in range(4) for hi in range(lo, 4)]
    for size in range(5):
        for family in combinations(intervals, size):
            claims = tuple(Claim(str(i), lo, hi) for i, (lo, hi) in enumerate(family))
            support = {
                tick for claim in claims for tick in range(claim.start, claim.end + 1)
            }
            optimum = next(
                count
                for count in range(len(claims) + 1)
                if any(
                    {
                        tick
                        for claim in subset
                        for tick in range(claim.start, claim.end + 1)
                    }
                    == support
                    for subset in combinations(claims, count)
                )
            )
            assert len(minimum_cover(claims).selected) == optimum


def test_checker_rejects_forged_or_duplicate_source_identity() -> None:
    claims = (Claim("a", 1, 3),)
    for selected in ((Claim("a", 1, 4),), (Claim("b", 1, 3),), (claims[0], claims[0])):
        with pytest.raises(ValueError, match="identities differ"):
            check_claim_covers(
                [(claims, ClaimCover(selected, (1,), ((1, 3),)))], Path("absent")
            )


def test_checked_retained_claim_covers() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_CLAIM_COVER_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD claim cover checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, cover_checker=checker)
    covers = result["claim_covers"]
    assert result["eligible_claim_count"] == 13170
    assert len(covers) == 2069
    assert sum(len(cover.selected) for cover in covers.values()) == 2458
    assert sum(bool(cover.phases) for cover in covers.values()) == 370
    account = site_support(root, "3840", cover_checker=checker)
    assert account["minimum_claim_cover"]["witnesses_bp"] == [82, 83, 105, 106, 107]
    assert len(account["minimum_claim_cover"]["claim_ids"]) == 5
    assert "uses the supplied Lean checker" in account["limitations"]
    claims = (Claim("a", 1, 3), Claim("b", 2, 5), Claim("c", 5, 7))
    check_claim_covers(
        [(claims, minimum_cover(claims)), ((), minimum_cover(()))], checker
    )
    with pytest.raises(ValueError, match="checker refused"):
        check_claim_covers(
            [(claims, ClaimCover((claims[0], claims[2]), (1, 6), ((1, 7),)))], checker
        )
    with pytest.raises(ValueError, match="checker refused"):
        check_claim_covers(
            [(claims, ClaimCover(claims, (1, 3, 6), ((1, 7),)))], checker
        )
