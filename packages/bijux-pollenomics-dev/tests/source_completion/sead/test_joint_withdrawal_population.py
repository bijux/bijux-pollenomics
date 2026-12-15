"""Check source-wide SEAD withdrawal accounting and explicit refusal."""

import os
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.sead import (
    joint_withdrawal_population as population,
)
from bijux_pollenomics_dev.source_completion.sead.temporal_support import Claim


def test_population_refuses_ambiguous_sites_and_invalid_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        population,
        "retained",
        lambda root: {
            "claim_rosters": {"a": (), "b": ()},
            "site_source_ids": {"a": "1", "b": "1"},
        },
    )
    with pytest.raises(ValueError, match="ambiguous"):
        population.retained_joint_loss_population(Path("."), 2, Path("unused"))
    monkeypatch.setattr(
        population,
        "retained",
        lambda root: {
            "claim_rosters": {"a": ()},
            "site_source_ids": {"a": "1"},
        },
    )
    with pytest.raises(ValueError, match="budget"):
        population.retained_joint_loss_population(Path("."), 3, Path("unused"))


def test_population_never_reports_unchecked_sites_as_checked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        population,
        "retained",
        lambda root: {
            "claim_rosters": {
                "a": (Claim("a", 0, 0),),
                "b": (Claim("b", 0, 10**9),),
                "c": (),
            },
            "site_source_ids": {"a": "1", "b": "2", "c": "3"},
        },
    )
    with pytest.raises(ValueError, match="checker refused"):
        population.retained_joint_loss_population(Path("."), 2, Path("/usr/bin/false"))
    accepted = []
    monkeypatch.setattr(
        population,
        "_check_interval_batch",
        lambda requests, checker, refusal: accepted.extend(requests),
    )
    result = population.retained_joint_loss_population(
        Path("."), 2, Path("injected-checker")
    )
    sites = cast(list[dict[str, Any]], result["sites"])
    assert len(accepted) == 1
    assert [v["status"] for v in sites] == [
        "checked",
        "work_limit_refused",
        "no_eligible_claims",
    ]
    assert "maximum_lost_years" not in sites[1]
    assert "maximum_lost_years" not in sites[2]


def test_checked_retained_population() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_JOINT_WITHDRAWAL_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD joint withdrawal checker was not selected")
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    result = population.retained_joint_loss_population(root, 2, Path(selected))
    assert (
        result["site_count"],
        result["checked_site_count"],
        result["work_limit_refused_site_count"],
        result["no_eligible_claims_site_count"],
    ) == (2069, 324, 46, 1699)
    sites = cast(list[dict[str, Any]], result["sites"])
    assert (
        sum(
            v["maximum_lost_years"] < v["pointwise_vulnerable_years"]
            for v in sites
            if v["status"] == "checked"
        )
        == 177
    )
    item = next(v for v in sites if v["source_site_id"] == "4064")
    assert (item["maximum_lost_years"], item["pointwise_vulnerable_years"]) == (3, 11)
