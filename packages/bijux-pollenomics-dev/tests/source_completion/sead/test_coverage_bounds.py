"""Check sharp per-year source-support attribution bounds."""

from fractions import Fraction
from itertools import product
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead.coverage_credit import (
    CoverageAccount,
    check_coverage_bounds,
    check_coverage_credits,
    check_joint_coverage_allocation,
    check_joint_credit_conservation,
)
from bijux_pollenomics_dev.source_completion.sead.site_support import site_support
from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    _check_interval_batch,
    diagnostics,
    retained,
    retained_site_claims,
)


def test_small_allocation_extrema_are_attainable() -> None:
    # A is the only supporter in year 2; both claims support year 1.
    totals = [
        a_year_one + 2
        for a_year_one, b_year_one in product(range(3), repeat=2)
        if a_year_one + b_year_one == 2
    ]
    assert (min(totals), max(totals)) == (2, 4)
    claims = (Claim("a", 1, 2), Claim("b", 1, 1))
    native = diagnostics(claims)
    assert native["exclusive"] == {"a": 1, "b": 0}
    assert native["credit"] == {"a": Fraction(3, 2), "b": Fraction(1, 2)}
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_coverage_bounds([], Path("absent"))


def test_checked_retained_coverage_bounds() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_COVERAGE_CREDIT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD coverage checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, bounds_checker=checker)
    assert result["coverage_credit_checked"] is True
    assert result["eligible_claim_count"] == 13170
    assert len(result["coverage_bounds"]) == 2069
    assert sum(len(site) for site in result["coverage_bounds"].values()) == 13170
    account = site_support(root, "3946", bounds_checker=checker)
    assert account["covered_integer_years"] == 32
    claim = next(
        row
        for row in account["coverage_credit_bounds"]
        if row["claim_id"].endswith(":dating_range:74")
    )
    assert (claim["minimum_exclusive_years"], claim["maximum_supported_years"]) == (
        28,
        30,
    )
    assert "not probability" in claim["scope"]
    claims = (Claim("a", 1, 2), Claim("b", 1, 1))
    native = diagnostics(claims)
    sample = CoverageAccount(
        claims, native["support"], native["phases"], native["credit"]
    )
    check_coverage_credits([sample], checker)
    assert check_coverage_bounds([sample], checker) == [{"a": (1, 2), "b": (0, 1)}]
    base: dict[str, object] = {
        "roster": [(0, (1, 2)), (1, (1, 2))],
        "phases": [(1, 2)],
        "denom": 2,
        "reported": [2, 2],
        "lower": [0, 0],
        "upper": [2, 2],
    }
    payloads: tuple[dict[str, object], ...] = (
        {"mode": "bounds", "requests": [{**base, "upper": [1, 2]}]},
        {
            "mode": "bounds",
            "requests": [{key: value for key, value in base.items() if key != "upper"}],
        },
        {"mode": "unknown", "requests": [base]},
    )
    for payload in payloads:
        with pytest.raises(ValueError, match="checker refused"):
            _check_interval_batch(payload, checker, "checker refused")


def test_joint_allocation_witness() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_COVERAGE_CREDIT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD coverage checker was not selected")
    checker = Path(selected)
    claims = (Claim("a", 1, 1), Claim("b", 1, 1))
    native = diagnostics(claims)
    account = CoverageAccount(
        claims, native["support"], native["phases"], native["credit"]
    )
    row = {"a": Fraction(7, 10), "b": Fraction(3, 10)}
    assert check_joint_coverage_allocation(account, {1: row}, checker) == row
    with pytest.raises(ValueError, match="checker refused"):
        check_joint_coverage_allocation(
            account, {1: {"a": Fraction(7, 10), "b": Fraction(7, 10)}}, checker
        )
    for bad in ({}, {1: row, 2: row}, {1: {"a": Fraction(1)}}):
        with pytest.raises(ValueError):
            check_joint_coverage_allocation(account, bad, checker)
    mixed = (Claim("a", 1, 1), Claim("b", 3, 3))
    native = diagnostics(mixed)
    account = CoverageAccount(
        mixed, native["support"], native["phases"], native["credit"]
    )
    valid = {
        1: {"a": Fraction(1), "b": Fraction(0)},
        3: {"a": Fraction(0), "b": Fraction(1)},
    }
    assert check_joint_coverage_allocation(account, valid, checker) == {"a": 1, "b": 1}
    swapped = {1: valid[3], 3: valid[1]}
    with pytest.raises(ValueError, match="checker refused"):
        check_joint_coverage_allocation(account, swapped, checker)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    _, retained_claims = retained_site_claims(root, "3946")
    native = diagnostics(retained_claims)
    account = CoverageAccount(
        retained_claims, native["support"], native["phases"], native["credit"]
    )
    allocation = {
        tick: {
            claim.identity: Fraction(1, len(supporters))
            if claim.identity in supporters
            else Fraction()
            for claim in retained_claims
        }
        for tick, supporters in account.support.items()
    }
    assert (
        check_joint_coverage_allocation(account, allocation, checker) == account.credit
    )

    import json
    import subprocess

    base = {
        "roster": [(0, (1, 1)), (1, (1, 1))],
        "phases": [(1, 1)],
        "denom": 10,
        "reported": [5, 5],
        "rows": [[7, 3]],
        "totals": [7, 3],
    }
    for request in (
        {**base, "totals": [3, 7]},
        {**base, "rows": []},
        {key: value for key, value in base.items() if key != "totals"},
    ):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps({"mode": "joint", "requests": [request]}).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0
    for payload in (
        {"mode": "joint", "requests": []},
        {"mode": "joint", "requests": None},
        {"mode": "joint"},
    ):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0


def test_joint_conservation_screen() -> None:
    """Only mismatched complete totals prove a shared assignment impossible."""
    selected = os.environ.get("BIJUX_LRA_SEAD_COVERAGE_CREDIT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD coverage checker was not selected")
    checker = Path(selected)
    claims = (Claim("a", 1, 1), Claim("b", 1, 1))
    native = diagnostics(claims)
    account = CoverageAccount(
        claims, native["support"], native["phases"], native["credit"]
    )
    assert (
        check_joint_credit_conservation(
            account, {"a": Fraction(7, 10), "b": Fraction(7, 10)}, checker
        )
        == "impossible"
    )
    assert (
        check_joint_credit_conservation(
            account, {"a": Fraction(7, 10), "b": Fraction(3, 10)}, checker
        )
        == "inconclusive"
    )
    for bad in (
        {"a": Fraction(1)},
        {"a": Fraction(1), "b": Fraction(-1)},
        {"a": True, "b": Fraction(0)},
    ):
        with pytest.raises(ValueError):
            check_joint_credit_conservation(account, bad, checker)  # type: ignore[arg-type]
    # Each owner has a different year; this conserves the aggregate but is impossible.
    disjoint = (Claim("a", 1, 1), Claim("b", 3, 3))
    native = diagnostics(disjoint)
    account = CoverageAccount(
        disjoint, native["support"], native["phases"], native["credit"]
    )
    assert (
        check_joint_credit_conservation(
            account, {"a": Fraction(2), "b": Fraction()}, checker
        )
        == "inconclusive"
    )
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    _, retained_claims = retained_site_claims(root, "3946")
    native = diagnostics(retained_claims)
    account = CoverageAccount(
        retained_claims, native["support"], native["phases"], native["credit"]
    )
    assert (
        check_joint_credit_conservation(account, account.credit, checker)
        == "inconclusive"
    )
    changed = dict(account.credit)
    changed[retained_claims[0].identity] += Fraction(1, 3)
    assert check_joint_credit_conservation(account, changed, checker) == "impossible"
    import json
    import subprocess

    base = {
        "mode": "conservation",
        "roster": [(0, (1, 1)), (1, (1, 1))],
        "phases": [(1, 1)],
        "denom": 10,
        "reported": [5, 5],
        "totals": [7, 7],
    }
    for request in (
        {**base, "totals": [7]},
        {**base, "reported": [4, 5]},
        {key: value for key, value in base.items() if key != "totals"},
    ):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0
