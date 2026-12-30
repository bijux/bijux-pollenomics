"""Canonical source-node groupings retain their raw evidence digests."""

from copy import deepcopy

import pytest

from .support import derive, source_rows


def test_equivalent_owner_spelling_does_not_create_a_second_selected_sample() -> None:
    rows = source_rows()
    plain = rows["observations"][0]
    padded = {**plain, "observation_id": " observation-2 "}
    for key in (
        "sample_id",
        "site_id",
        "country_code",
        "build_id",
        "source_snapshot_id",
    ):
        padded[key] = f" {plain[key]} "
    rows["observations"].append(padded)
    initial = deepcopy(rows)
    result = derive(rows)
    assert rows == initial
    assert not result.admission_refusals
    assert result.reconciliation.selected_sample_count == 1
    assert len(result.nodes) == 3
    assert {node.source_record_id for node in result.nodes} == {"sample-SE"}
    assert {node.observation_ids for node in result.nodes} == {
        ("observation-1", "observation-2")
    }


@pytest.mark.parametrize("source_code", ["TRSH", None])
def test_spore_relationship_cannot_supply_a_pollen_ecological_code(
    source_code: str | None,
) -> None:
    rows = source_rows(source_code=source_code)
    variable = rows["variables"][0]
    semantics = [
        {
            "source_element": "spore",
            "source_element_type": "spore",
            "source_ecological_group": "TRSH",
        }
    ]
    variable["source_semantics"] = semantics
    result = derive(rows)
    assert {node.node_level for node in result.nodes} == {
        "source_sample_presence",
        "source_taxon",
    }
    assert [refusal.reason_code for refusal in result.facet_refusals] == [
        "source_ecological_element_unresolved"
    ]

    semantics.append(
        {
            "source_element": "pollen",
            "source_element_type": "pollen",
            "source_ecological_group": "TRSH",
        }
    )
    control = derive(rows)
    assert {
        node.source_ecological_group
        for node in control.nodes
        if node.node_level == "source_ecological_code"
    } == {"TRSH"}
