"""Verify per-year source-claim withdrawal certificates and witnesses."""

from itertools import combinations
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead.claim_withdrawal import (
    check_withdrawals,
    pointwise_withdrawal,
)
from bijux_pollenomics_dev.source_completion.sead.site_support import site_support
from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    _check_interval_batch,
    retained,
)


def test_pointwise_screen_matches_all_small_withdrawal_subsets() -> None:
    claims = (Claim("a", 1, 3), Claim("b", 2, 4), Claim("c", 4, 4))
    support = {
        tick: {claim.identity for claim in claims if claim.start <= tick <= claim.end}
        for tick in range(1, 5)
    }
    identities = tuple(claim.identity for claim in claims)
    for budget in range(4):
        result = pointwise_withdrawal(support, budget)
        robust_ticks = {
            tick for lo, hi in result.robust_phases for tick in range(lo, hi + 1)
        }
        for tick, supporters in support.items():
            expected = all(
                bool(supporters - set(withdrawn))
                for count in range(budget + 1)
                for withdrawn in combinations(identities, count)
            )
            assert (tick in robust_ticks) == expected


def test_pointwise_witnesses_do_not_imply_joint_removal() -> None:
    support = {1: {"a"}, 2: {"b"}}
    result = pointwise_withdrawal(support, 1)
    assert result.vulnerable_phases == ((1, 2),)
    assert result.vulnerable_witnesses == ((1, ("a",)), (2, ("b",)))
    assert all(
        any(ids - {removed} for ids in support.values()) for removed in ("a", "b")
    )


def test_invalid_inputs_are_refused_before_checker_execution() -> None:
    absent = Path("absent")
    claims = (Claim("a", 1, 2),)
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_withdrawals([], (1,), absent)
    for budgets in ((), (1, 1), (True,), (-1,)):
        with pytest.raises(ValueError, match="budget"):
            check_withdrawals([(claims, {1: {"a"}, 2: {"a"}})], budgets, absent)
    with pytest.raises(ValueError, match="source claim roster"):
        check_withdrawals([(claims, {1: {"a"}})], (1,), absent)
    with pytest.raises(ValueError, match="source claim roster"):
        check_withdrawals([(claims, {1: {"b"}, 2: {"a"}})], (1,), absent)
    with pytest.raises(ValueError, match="Distinct claims"):
        check_withdrawals(
            [((claims[0], claims[0]), {1: {"a"}, 2: {"a"}})], (1,), absent
        )


def test_checked_retained_withdrawal_support() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_CLAIM_WITHDRAWAL_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD claim withdrawal checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, withdrawal_checker=checker, withdrawal_budgets=(0, 1, 2, 3))
    assert result["eligible_claim_count"] == 13170
    screens = result["pointwise_withdrawals"]
    assert len(screens) == 2069
    for index, expected in enumerate((11159, 9859, 4652, 3986)):
        count = sum(
            sum(hi - lo + 1 for lo, hi in site[index].robust_phases)
            for site in screens.values()
        )
        assert count == expected
    account = site_support(
        root, "3840", withdrawal_checker=checker, withdrawal_budgets=(2,)
    )
    item = account["pointwise_withdrawal_support"][0]
    assert item["vulnerable_phases_bp"] == ((106, 106),)
    assert len(item["vulnerable_year_witnesses"][0]["claim_ids"]) == 2
    assert "each year separately" in item["scope"]
    for roster, rows in (
        ([(0, (1, 3)), (1, (2, 4))], [{"tick": 1, "budget": 1, "robust": True}]),
        ([(0, (1, 3)), (0, (2, 4))], [{"tick": 2, "budget": 1, "robust": True}]),
    ):
        with pytest.raises(ValueError, match="checker refused"):
            _check_interval_batch(
                [{"roster": roster, "rows": rows}], checker, "checker refused"
            )
