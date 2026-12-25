"""Native dating IDs must preserve shared and unresolved evidence."""

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.dating_control_lineage import (
    distinct_documented_assays,
    pair_controls,
    read_controls,
)


def row(
    control: int, assay: int | None, lab: str | None, depth: int, age: int
) -> dict[str, object]:
    return {
        "chroncontrolid": control,
        "depth": depth,
        "thickness": 1,
        "geochron": {
            "geochronid": assay,
            "labnumber": lab,
            "geochronage": age,
            "geochrontype": "Carbon-14",
            "geochronmaterialdated": "plant",
        },
    }


def test_shared_assay_is_not_two_independent_confirmations() -> None:
    a = read_controls([row(1, 7, "L-7", 10, 100)])
    b = read_controls([row(2, 7, "L-7", 10, 100)])
    result = pair_controls(a, b)
    assert result["relationship"] == "shared_source_assay"
    assert len(result["shared_assays"]) == 1
    assert result["complete_overlap"] == "unresolved"


def test_distinct_assays_need_actual_records_and_missing_does_not_prove_independence() -> (
    None
):
    controls = read_controls([row(1, 7, "L-7", 10, 100), row(2, 8, "L-8", 20, 200)])
    assert tuple(c.geochron_id for c in distinct_documented_assays(controls)) == (7, 8)
    missing = read_controls([row(3, None, None, 10, 100)])
    assert (
        pair_controls(controls, missing)["relationship"]
        == "unresolved_no_shared_assay_witness"
    )
    with pytest.raises(ValueError, match="separately documented"):
        distinct_documented_assays(missing)


def test_conflicting_same_assay_refuses() -> None:
    first = read_controls([row(1, 7, "L-7", 10, 100)])
    conflicting = read_controls([row(2, 7, "L-7", 10, 101)])
    with pytest.raises(ValueError, match="Conflicting native"):
        pair_controls(first, conflicting)


def test_shared_id_without_lab_is_not_qualified_assay() -> None:
    first = read_controls([row(1, 7, None, 10, 100)])
    second = read_controls([row(2, 7, None, 10, 100)])
    assert (
        pair_controls(first, second)["relationship"]
        == "unresolved_no_shared_assay_witness"
    )


def test_same_lab_label_with_different_ids_is_only_a_candidate() -> None:
    first = read_controls([row(1, 7, "L-7", 10, 100)])
    second = read_controls([row(2, 8, "L-7", 10, 100)])
    result = pair_controls(first, second)
    assert result["relationship"] == "possible_shared_lab_label"
    assert result["shared_assays"] == []
    assert (
        result["candidate_lab_links"][0]["status"]
        == "same_lab_label_identity_unresolved"
    )
    missing_id = read_controls([row(3, None, "L-7", 10, 100)])
    assert (
        pair_controls(first, missing_id)["relationship"] == "possible_shared_lab_label"
    )
