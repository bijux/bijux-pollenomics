"""Native occurrence identities never imply independent dating evidence."""

from copy import deepcopy
from decimal import Decimal
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.dating_control_graph import (
    build_occurrence_graph,
)


def _control(control: int, assay: int | None, depth: object = 10) -> dict[str, Any]:
    return {
        "chroncontrolid": control,
        "depth": depth,
        "geochron": {
            "geochronid": assay,
            "labnumber": "LAB-1",
            "geochronage": Decimal("100.00"),
            "geochrontype": "Carbon-14",
            "geochronmaterialdated": "plant",
        },
    }


def _source(models: list[tuple[int | None, list[object]]]) -> dict[str, Any]:
    return {
        "site_id": 10,
        "collection_unit_id": 20,
        "dataset_id": 1,
        "chronologies": {
            "present": True,
            "value": [
                {"chronology": {"chronologyid": model, "chroncontrols": controls}}
                for model, controls in models
            ],
        },
    }


def test_shared_assay_remains_one_source_identifier_not_two_confirmations() -> None:
    first = _control(1, 7)
    second = deepcopy(first)
    second["chroncontrolid"] = 2
    graph = build_occurrence_graph({1: _source([(3, [first]), (4, [second])])})
    assert len(graph["controls"]) == 2
    link = graph["assay_links"][0]
    assert link["native_model_scopes"] == 2
    assert link["status"] == "shared_native_assay_identifier"
    assert link["independent_confirmations"] == "not_established"
    assert graph["source_authorization"] == "not_established_by_this_transformation"
    assert graph["controls"][0]["source_control"]["fields"]["geochron"]["fields"][
        "geochronage"
    ] == {"kind": "decimal", "value": "100.00"}


def test_distinct_documented_source_assays_do_not_establish_independence() -> None:
    first, second = _control(1, 7), _control(2, 8, 20)
    second["geochron"]["labnumber"] = "LAB-2"
    graph = build_occurrence_graph({1: _source([(3, [first, second])])})
    assert [row["native_assay_id"] for row in graph["assay_links"]] == [7, 8]
    assert all(
        row["status"] == "one_native_model_or_unit" for row in graph["assay_links"]
    )
    assert all(
        row["independent_confirmations"] == "not_established"
        for row in graph["assay_links"]
    )


def test_duplicate_and_conflicting_occurrences_both_remain_visible() -> None:
    first, second = _control(1, 7), _control(1, 7, 11)
    graph = build_occurrence_graph(
        {1: _source([(3, [first, second]), (4, [_control(2, 7)])])}
    )
    assert len(graph["controls"]) == 3
    link = graph["assay_links"][0]
    assert link["status"] == "unresolved_source_identity"
    assert link["reason_codes"] == [
        "repeated_assay_identifier_within_model",
        "source_assay_payload_or_depth_conflict",
        "repeated_control_identifier_within_model",
    ]
    assert len(link["control_occurrences"]) == 3


def test_missing_null_empty_and_invalid_source_states_remain_distinct() -> None:
    rows = {
        i: {
            "site_id": i,
            "collection_unit_id": i,
            "dataset_id": i,
            "chronologies": state,
        }
        for i, state in enumerate(
            (
                {"present": False, "value": None},
                {"present": True, "value": None},
                {"present": True, "value": []},
                {"present": True, "value": "bad"},
            ),
            1,
        )
    }
    graph = build_occurrence_graph(rows)
    assert [row["chronology_field_status"] for row in graph["datasets"]] == [
        "omitted",
        "null",
        "empty",
        "invalid",
    ]
    assert graph["controls"] == []


@pytest.mark.parametrize("invalid", [True, 1.0, "1", 0, -1])
def test_numeric_aliases_cannot_be_used_as_native_owners(invalid: object) -> None:
    source = _source([])
    source["dataset_id"] = invalid
    with pytest.raises(ValueError, match="different native owner"):
        build_occurrence_graph({1: source})


def test_missing_assay_identity_and_unidentified_model_are_not_shared() -> None:
    graph = build_occurrence_graph(
        {1: _source([(None, [_control(1, 7)]), (4, [_control(2, None)])])}
    )
    assert len(graph["controls"]) == 2
    assert graph["assay_links"][0]["reason_codes"] == ["unresolved_model_identity"]
    assert graph["controls"][1]["native_assay_id_field"] == {
        "present": True,
        "value": None,
    }


def test_same_laboratory_label_is_a_lead_not_a_shared_identity() -> None:
    first, second = _control(1, 7), _control(2, 8)
    graph = build_occurrence_graph({1: _source([(3, [first]), (4, [second])])})
    assert len(graph["laboratory_leads"]) == 1
    assert (
        graph["laboratory_leads"][0]["status"] == "same_lab_label_identity_unresolved"
    )
    assert all(
        row["status"] != "shared_native_assay_identifier"
        for row in graph["assay_links"]
    )


def test_mixed_invalid_dataset_keys_refuse_before_sorting_or_joining() -> None:
    with pytest.raises(ValueError, match="native dataset owner"):
        build_occurrence_graph(cast(Any, {1: _source([]), "2": _source([])}))


def test_source_object_cannot_impersonate_decimal_encoding() -> None:
    first, second = _control(1, 7), _control(2, 7)
    second["geochron"]["geochronage"] = {"kind": "decimal", "value": "100.00"}
    graph = build_occurrence_graph({1: _source([(3, [first]), (4, [second])])})
    assert graph["assay_links"][0]["status"] == "unresolved_source_identity"
    assert (
        "source_assay_payload_or_depth_conflict"
        in graph["assay_links"][0]["reason_codes"]
    )
    assert (
        graph["controls"][0]["source_control"] != graph["controls"][1]["source_control"]
    )


def test_same_native_unit_cannot_join_conflicting_site_owners() -> None:
    first, second = _source([(3, [_control(1, 7)])]), _source([(4, [_control(2, 7)])])
    second["dataset_id"] = 2
    second["site_id"] = 11
    with pytest.raises(ValueError, match="conflicting site owners"):
        build_occurrence_graph({1: first, 2: second})


def test_repeated_model_and_control_ids_do_not_become_qualified_links() -> None:
    graph = build_occurrence_graph(
        {1: _source([(3, [_control(1, 7), _control(1, 8)]), (3, [_control(2, 7)])])}
    )
    assert len(graph["models"]) == 2
    assert all(
        row["model_identity_status"] == "repeated_within_dataset"
        for row in graph["models"]
    )
    assert [row["control_identity_status"] for row in graph["controls"]] == [
        "repeated_within_model",
        "repeated_within_model",
        "reported",
    ]
    assert all(
        row["status"] == "unresolved_source_identity" for row in graph["assay_links"]
    )
    assert (
        "repeated_control_identifier_within_model"
        in graph["assay_links"][1]["reason_codes"]
    )
