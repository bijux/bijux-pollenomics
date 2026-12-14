"""Verify the exhaustive source-claim split classification."""

import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead.single_split import (
    check_single_splits,
)
from bijux_pollenomics_dev.source_completion.sead.site_support import site_support
from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    _check_interval_batch,
    diagnostics,
    retained,
)


def test_source_split_account_rejects_omissions_and_changed_counts() -> None:
    claims = (Claim("a", 1, 2), Claim("b", 2, 4), Claim("c", 4, 5))
    result = diagnostics(claims)
    assert result["splits"] == [("b", 1, 5, 4)]
    absent = Path("absent")
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_single_splits([], absent)
    with pytest.raises(ValueError, match="source claim roster"):
        check_single_splits([(claims, result["support"], result["phases"], [])], absent)
    with pytest.raises(ValueError, match="source claim roster"):
        check_single_splits(
            [(claims, result["support"], result["phases"], [("b", 1, 5, 5)])], absent
        )
    with pytest.raises(ValueError, match="Distinct claims"):
        check_single_splits([((claims[0], claims[0]), {}, [], [])], absent)
    assert diagnostics((Claim("a", 1, 5), Claim("b", 5, 7)))["splits"] == []


def test_checked_retained_single_splits() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_SINGLE_SPLIT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD single-split checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, single_split_checker=checker)
    assert result["single_split_checked"] is True
    assert result["eligible_claim_count"] == 13170
    assert len(result["sites"]) == 2069
    assert sum(len(site["phases"]) for site in result["sites"].values()) == 1822
    assert sum(len(site["splits"]) for site in result["sites"].values()) == 37
    assert (
        sum(
            len({(lo, hi) for _, lo, hi, _ in site["splits"]})
            for site in result["sites"].values()
        )
        == 33
    )
    account = site_support(root, "4098", single_split_checker=checker)
    assert account["single_claim_split_check"]["status"] == "checked"
    assert any(
        row["claim_id"].endswith(":dating_range:8")
        and row["phase_bp"] == [215, 565]
        and row["remaining_supported_years"] == 348
        for row in account["individual_withdrawal_splits"]
    )
    roster = [(0, (1, 2)), (1, (2, 4)), (2, (4, 5))]
    for selected_ids in ([], [0], [1, 1], [3]):
        with pytest.raises(ValueError, match="checker refused"):
            _check_interval_batch(
                [
                    {
                        "roster": roster,
                        "phases": [(1, 5)],
                        "targets": [{"lo": 1, "hi": 5, "selected": selected_ids}],
                    }
                ],
                checker,
                "checker refused",
            )
