"""Population controls distinguish source conservation from scientific readiness."""

from dataclasses import replace
from hashlib import sha256

import pytest

from bijux_pollenomics.analysis.lra.completeness.audit import (
    Execution,
    Publication,
    RunOutcome,
    reconcile_requests,
)
from bijux_pollenomics.analysis.lra.completeness.requests import (
    RunKey,
    partition_requests,
)


def key(site: int, window: int = 0, method: str = "observations") -> RunKey:
    return RunKey(
        "synthetic-source-edition",
        "declared-synthetic-frame",
        "site",
        str(site),
        sha256(f"synthetic-owner-chain:{site}".encode()).hexdigest(),
        "unselected",
        str(window),
        "unreviewed",
        method,
        "declared-default",
    )


def blocked(item: RunKey) -> RunOutcome:
    return RunOutcome(
        item,
        "ineligible",
        "not_attempted",
        "scientific_inputs_unqualified",
        publication="private",
    )


def test_scale_retains_every_site_and_separate_waterbody_row() -> None:
    sites = [
        key(site, window, method)
        for site in range(1001)
        for window in range(25)
        for method in ("observations", "regional", "local")
    ]
    lakes = [
        replace(key(lake), entity_kind="waterbody", method="inventory")
        for lake in range(40565)
    ]
    for reference in (sites, lakes):
        shards = partition_requests(reference, shard_count=7)
        returned = [blocked(item) for shard in shards for item in shard]
        audit = reconcile_requests(
            reference, reference, returned, [row.key for row in returned]
        )
        assert audit["operationally_complete"] is True
        assert audit["expected_requests"] == len(reference)
        assert (
            audit["scientific_admission"] == "not_established_by_request_conservation"
        )
    assert len(sites) == 75075 and len(lakes) == 40565


@pytest.mark.parametrize(
    "mutation", ["co_omission", "duplicate_shard", "missing_shard", "owner_swap"]
)
def test_independent_reference_rejects_equal_totals_and_shared_omission(
    mutation: str,
) -> None:
    native_reference = [key(site) for site in range(1001)]
    planned = list(native_reference)
    returned = list(native_reference)
    if mutation == "co_omission":
        planned.pop()
        returned.pop()
    elif mutation == "duplicate_shard":
        returned.extend(partition_requests(returned, shard_count=5)[0])
    elif mutation == "missing_shard":
        omitted = set(partition_requests(returned, shard_count=5)[-1])
        returned = [item for item in returned if item not in omitted]
    else:
        returned[-1] = key(9999)
    audit = reconcile_requests(
        native_reference, planned, [blocked(item) for item in returned], returned
    )
    assert audit["operationally_complete"] is False
    if mutation == "co_omission":
        assert audit["differences"]["planned"]["missing"] == (
            native_reference[-1].identity,
        )
    if mutation == "owner_swap":
        assert len(returned) == len(native_reference)
        assert audit["differences"]["returned"]["missing"]
        assert audit["differences"]["returned"]["extra"]


def test_partition_order_and_unrelated_requests_cannot_change_content_keys() -> None:
    reference = [key(site) for site in range(70)]
    assert partition_requests(reference, shard_count=5) == partition_requests(
        reference[::-1], shard_count=5
    )
    before = {
        item: shard
        for shard, items in enumerate(partition_requests(reference, shard_count=5))
        for item in items
    }
    after = {
        item: shard
        for shard, items in enumerate(
            partition_requests([*reference, key(9999)], shard_count=5)
        )
        for item in items
    }
    assert all(after[item] == shard for item, shard in before.items())
    assert sorted(
        item
        for items in partition_requests(reference, shard_count=13)
        for item in items
    ) == sorted(reference)


@pytest.mark.parametrize(
    "execution,complete",
    [
        ("valid", True),
        ("diagnosed_infeasible", True),
        ("pending", False),
        ("technical_failure", False),
    ],
)
def test_execution_balance_and_publication_withholding_are_separate(
    execution: Execution, complete: bool
) -> None:
    item = key(1)
    row = RunOutcome(
        item, "eligible", execution, "declared_outcome", publication="withheld"
    )
    audit = reconcile_requests([item], [item], [row], [item])
    assert audit["operationally_complete"] is complete
    stage = audit["stages"]["observations"]
    assert stage["requested"] == stage["eligible"] == 1
    assert stage["publication"] == {"withheld": 1}
    assert stage["population_balance"] is True


def test_denied_and_ineligible_requests_cannot_claim_execution() -> None:
    with pytest.raises(ValueError, match="populations disagree"):
        RunOutcome(key(1), "rights_withheld", "valid", "denied")
    with pytest.raises(ValueError, match="populations disagree"):
        RunOutcome(key(1), "eligible", "not_attempted", "unobserved")
    with pytest.raises(ValueError, match="nonempty"):
        reconcile_requests([], [], [], [])
    with pytest.raises(ValueError, match="Repeated"):
        partition_requests([key(1), key(1)], shard_count=2)


def test_every_request_axis_and_rendered_roster_is_bound() -> None:
    original = key(1)
    for field in original.__dataclass_fields__:
        changed = replace(
            original,
            **{
                field: "f" * 64
                if field == "native_owner_sha256"
                else getattr(original, field) + "-changed"
            },
        )
        assert changed.identity != original.identity
    audit = reconcile_requests([original], [original], [blocked(original)], [])
    assert audit["operationally_complete"] is False
    assert audit["differences"]["rendered"]["missing"] == (original.identity,)


@pytest.mark.parametrize("disclosure", ["private", "public"])
def test_analysis_denial_cannot_assert_a_data_release(disclosure: Publication) -> None:
    with pytest.raises(ValueError, match="Rights-withheld"):
        RunOutcome(
            key(1), "rights_withheld", "not_attempted", "denied", publication=disclosure
        )


def test_empty_shard_multiplicity_cannot_hide_in_flattened_keys() -> None:
    from bijux_pollenomics.analysis.lra.completeness.shards import (
        declared_shards,
        shards_match,
    )

    expected = declared_shards([key(1)], shard_count=5)
    empty = next(row for row in expected if not row.request_ids)
    missing = tuple(row for row in expected if row != empty)
    duplicated = (*expected, empty)
    assert [item for row in missing for item in row.request_ids] == [
        item for row in duplicated for item in row.request_ids
    ]
    assert shards_match(expected, tuple(reversed(expected))) is True
    assert shards_match(expected, missing) is False
    assert shards_match(expected, duplicated) is False
    changed = (replace(expected[0], plan_sha256="f" * 64), *expected[1:])
    assert shards_match(expected, changed) is False
