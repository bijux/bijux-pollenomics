"""Verify exact equal-credit source accounts and conservation."""

from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead.coverage_credit import (
    CoverageAccount,
    check_coverage_credits,
)
from bijux_pollenomics_dev.source_completion.sead.site_support import site_support
from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    _check_interval_batch,
    diagnostics,
    retained,
)


def test_coextensive_claims_share_credit_and_tampering_is_refused() -> None:
    claims = (Claim("a", 1, 2), Claim("b", 1, 2))
    native = diagnostics(claims)
    assert native["credit"] == {"a": Fraction(1), "b": Fraction(1)}
    assert diagnostics(tuple(reversed(claims)))["credit"] == native["credit"]
    absent = Path("absent")
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_coverage_credits([], absent)
    changed = CoverageAccount(
        claims,
        native["support"],
        native["phases"],
        {"a": Fraction(0), "b": Fraction(2)},
    )
    with pytest.raises(ValueError, match="source claim roster"):
        check_coverage_credits([changed], absent)
    with pytest.raises(ValueError, match="Distinct claims"):
        check_coverage_credits(
            [CoverageAccount((claims[0], claims[0]), {}, [], {})], absent
        )


def test_checked_retained_coverage_credits() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_COVERAGE_CREDIT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD coverage-credit checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, credit_checker=checker)
    assert result["coverage_credit_checked"] is True
    assert result["eligible_claim_count"] == 13170
    assert len(result["sites"]) == 2069
    assert sum(len(site["support"]) for site in result["sites"].values()) == 11159
    assert all(
        sum(site["credit"].values(), Fraction()) == len(site["support"])
        for site in result["sites"].values()
    )
    account = site_support(root, "3946", credit_checker=checker)
    assert account["coverage_credit_check"]["status"] == "checked"
    claim = next(
        row
        for row in account["claim_coverage"]
        if row["claim_id"].endswith(":dating_range:74")
    )
    assert Fraction(
        claim["equal_credit_numerator"], claim["equal_credit_denominator"]
    ) / account["covered_integer_years"] == Fraction(43, 48)
    roster = [(0, (1, 2)), (1, (1, 2))]
    for denom, reported in ((2, [1, 3]), (3, [3, 3]), (0, [0, 0])):
        with pytest.raises(ValueError, match="checker refused"):
            _check_interval_batch(
                [
                    {
                        "roster": roster,
                        "phases": [(1, 2)],
                        "denom": denom,
                        "reported": reported,
                    }
                ],
                checker,
                "checker refused",
            )


def test_feature_partition_preserves_source_claim_credit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regroup one retained feature while preserving every source claim."""
    import copy
    import json

    from bijux_pollenomics_dev.source_completion.sead import temporal_support

    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    path = "data/sead/normalized/nordic_temporal_evidence.geojson"
    read_source = temporal_support._source
    source = json.loads(read_source(root, path))
    index = next(
        i
        for i, feature in enumerate(source["features"])
        if feature["properties"]["record_count"] > 1
    )
    original = source["features"][index]
    ids = original["properties"]["temporal_semantics"]["chronology_claim_ids"]
    children = []
    for part in (ids[:1], ids[1:]):
        child = copy.deepcopy(original)
        child["properties"]["temporal_semantics"]["chronology_claim_ids"] = part
        child["properties"]["record_count"] = len(part)
        children.append(child)
    baseline = temporal_support.retained(root)
    source["features"][index : index + 1] = children

    def transformed_source(base: Path, name: str) -> bytes:
        if name == path:
            return json.dumps(source).encode()
        return read_source(base, name)

    monkeypatch.setattr(temporal_support, "_source", transformed_source)
    regrouped = temporal_support.retained(root)
    site = original["properties"]["site_uuid"]
    assert regrouped["sites"][site] == baseline["sites"][site]
    assert regrouped["eligible_claim_count"] == baseline["eligible_claim_count"]
    assert regrouped["feature_count"] == baseline["feature_count"] + 1
    credits = baseline["sites"][site]["credit"]
    original_total = sum((credits[identity] for identity in ids), Fraction())
    children_total = sum(
        (
            sum(
                (
                    credits[identity]
                    for identity in child["properties"]["temporal_semantics"][
                        "chronology_claim_ids"
                    ]
                ),
                Fraction(),
            )
            for child in children
        ),
        Fraction(),
    )
    assert children_total == original_total
    children[1]["properties"]["temporal_semantics"]["chronology_claim_ids"][0] = ids[0]
    with pytest.raises(ValueError, match="Source claim ownership or bounds differ"):
        temporal_support.retained(root)


def test_grouped_credit_refuses_changed_source_accounts() -> None:
    from bijux_pollenomics_dev.source_completion.sead.coverage_credit import (
        check_grouped_coverage_credits,
    )

    claims = (Claim("a", 1, 2), Claim("b", 1, 2), Claim("c", 2, 3))
    native = diagnostics(claims)
    changed = CoverageAccount(claims, native["support"], native["phases"], {})
    with pytest.raises(ValueError, match="source claim roster"):
        check_grouped_coverage_credits([changed], Path("absent"))


def test_checked_retained_grouped_coverage_credit() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_COVERAGE_CREDIT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD coverage-credit checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, grouped_credit_checker=checker)
    assert result["grouped_credit_checked"] is True
    assert result["coverage_credit_checked"] is True
    assert result["eligible_claim_count"] == 13170
    assert len(result["sites"]) == 2069
    account = site_support(root, "3946", grouped_credit_checker=checker)
    assert (
        "Selected claim diagnostics use the supplied Lean checker."
        in account["limitations"]
    )
    assert "No Lean checker was invoked." not in account["limitations"]
    groups = account["grouped_coverage_credit"]
    assert (
        sum(
            (
                Fraction(group["credit_numerator"], group["credit_denominator"])
                for group in groups
            ),
            Fraction(),
        )
        == account["covered_integer_years"]
    )
    assert {identity for group in groups for identity in group["claim_ids"]} == {
        claim["claim_id"] for claim in account["claim_coverage"]
    }
    json.dumps(account)

    request = {
        "roster": [(0, (1, 2)), (1, (1, 2))],
        "phases": [(1, 2)],
        "denom": 2,
        "reported": [2, 2],
        "groups": [(2, (1, 2))],
        "totals": [4],
    }
    _check_interval_batch(
        {"mode": "grouped", "requests": [request]}, checker, "refused"
    )
    for change in (
        {"groups": [(1, (1, 2))]},
        {"groups": [(2, (1, 3))]},
        {"groups": [(0, (1, 2)), (2, (1, 2))], "totals": [0, 4]},
        {"totals": [3]},
        {"reported": [1, 3]},
    ):
        with pytest.raises(ValueError, match="refused"):
            _check_interval_batch(
                {"mode": "grouped", "requests": [{**request, **change}]},
                checker,
                "refused",
            )
