"""Check one shared withdrawal against exact SEAD source support."""

from dataclasses import replace
from itertools import combinations, combinations_with_replacement
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.sead.joint_withdrawal import (
    check_joint_loss,
    maximum_joint_loss,
    retained_site_joint_loss,
)
from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    retained_site_claims,
)


def test_joint_loss_distinguishes_pointwise_vulnerability() -> None:
    claims = (Claim("a", 0, 0), Claim("b", 2, 2))
    result = maximum_joint_loss(claims, 1)
    assert result.withdrawn == ("a",)
    assert result.lost_years == (0,)
    assert result.pointwise_vulnerable == 2
    assert result.candidates_examined == 3
    assert maximum_joint_loss((), 0).lost_years == ()
    with pytest.raises(ValueError, match="budget"):
        maximum_joint_loss(claims, 3)
    with pytest.raises(ValueError, match="work limit"):
        maximum_joint_loss((Claim("wide", 0, 10**9),), 1)
    with pytest.raises(ValueError, match="work limit"):
        maximum_joint_loss(claims, 1, max_operations=1)
    too_many_candidates = tuple(Claim(str(i), i * 25, i * 25 + 24) for i in range(200))
    with pytest.raises(ValueError, match="work limit"):
        maximum_joint_loss(too_many_candidates, 2)
    with pytest.raises(ValueError, match="Distinct claims"):
        maximum_joint_loss((claims[0], claims[0]), 1)


def test_joint_loss_matches_small_exhaustive_withdrawals() -> None:
    intervals = [(lo, hi) for lo in range(4) for hi in range(lo, 4)]
    families = 0
    for size in range(1, 6):
        for family in combinations_with_replacement(intervals, size):
            claims = tuple(Claim(str(i), lo, hi) for i, (lo, hi) in enumerate(family))
            original = {
                tick for claim in claims for tick in range(claim.start, claim.end + 1)
            }
            for budget in (1, 2):
                best = max(
                    len(
                        original
                        - {
                            tick
                            for claim in claims
                            if claim.identity not in removed
                            for tick in range(claim.start, claim.end + 1)
                        }
                    )
                    for count in range(min(budget, size) + 1)
                    for removed in combinations(
                        (claim.identity for claim in claims), count
                    )
                )
                assert len(maximum_joint_loss(claims, budget).lost_years) == best
            families += 1
    assert families == 3002


def test_checked_retained_joint_withdrawal() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_JOINT_WITHDRAWAL_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD joint withdrawal checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    account = retained_site_joint_loss(root, "4064", 2, checker)
    assert account["claim_count"] == 27
    assert account["maximum_lost_years"] == 3
    assert account["pointwise_vulnerable_years"] == 11
    assert account["candidates_examined"] == 379
    ids = account["withdrawn_claim_ids"]
    assert isinstance(ids, list) and {item.rsplit(":", 1)[-1] for item in ids} == {
        "116",
        "99",
    }
    larger = retained_site_joint_loss(root, "4191", 2, checker)
    assert larger["claim_count"] == 134
    assert larger["maximum_lost_years"] == 2
    assert larger["pointwise_vulnerable_years"] == 29
    connected = retained_site_joint_loss(root, "4098", 2, checker)
    assert connected["claim_count"] == 95
    assert connected["maximum_lost_years"] == 285
    assert connected["pointwise_vulnerable_years"] == 301
    connected_ids = connected["withdrawn_claim_ids"]
    assert isinstance(connected_ids, list)
    assert {item.rsplit(":", 1)[-1] for item in connected_ids} == {
        "25",
        "39",
    }
    _, source_claims = retained_site_claims(root, "4098")
    intervals = [set(range(c.start, c.end + 1)) for c in source_claims]
    original = set().union(*intervals)
    independent_maximum = max(
        len(
            original
            - set().union(
                *(
                    ticks
                    for index, ticks in enumerate(intervals)
                    if index not in removed
                )
            )
        )
        for removed in combinations(range(len(intervals)), 2)
    )
    assert len(original) == 364
    assert independent_maximum == connected["maximum_lost_years"]

    claims = (Claim("a", 0, 0), Claim("b", 2, 2))
    result = maximum_joint_loss(claims, 1)
    check_joint_loss(claims, result, checker)
    with pytest.raises(ValueError, match="checker refused"):
        check_joint_loss(claims, replace(result, pointwise_vulnerable=1), checker)
    with pytest.raises(ValueError, match="checker refused"):
        check_joint_loss(claims, replace(result, lost_years=()), checker)
    with pytest.raises(ValueError, match="source roster"):
        check_joint_loss(claims, replace(result, withdrawn=("missing",)), checker)
    with pytest.raises(ValueError, match="source roster"):
        check_joint_loss(claims, replace(result, lost_years=(False,)), checker)
    check_joint_loss((), maximum_joint_loss((), 0), checker)
    oversized = {
        "roster": [[0, [0, 10**9]]],
        "phases": [[0, 10**9]],
        "budget": 2,
        "claimed": 0,
        "pointwise": 0,
        "witness": [],
        "lost": [],
    }
    refused = subprocess.run(
        [str(checker)],
        input=json.dumps([oversized]).encode(),
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert (refused.returncode, refused.stdout) == (1, b"rejected\n")
    expensive = {
        "roster": [[i, [i * 25, i * 25 + 24]] for i in range(200)],
        "phases": [[0, 4999]],
        "budget": 2,
        "claimed": 0,
        "pointwise": 0,
        "witness": [],
        "lost": [],
    }
    refused = subprocess.run(
        [str(checker)],
        input=json.dumps([expensive]).encode(),
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert (refused.returncode, refused.stdout) == (1, b"rejected\n")
