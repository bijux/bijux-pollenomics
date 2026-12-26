"""Keep chronology populations invariant under endpoint order and replay."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.site_inventory.merging import (
    merge_neotoma_site_rows,
)


def site(chronologies: object) -> dict:
    dataset = {"datasetid": 3, "datasettype": "pollen", "samples": []}
    if chronologies != "absent":
        dataset["chronologies"] = chronologies
    return {
        "siteid": 1,
        "collectionunits": [{"collectionunitid": 2, "datasets": [dataset]}],
    }


def test_inconsistent_chronology_populations_are_refused_in_both_orders() -> None:
    first = site([{"chronology": {"chronologyid": 5}}])
    second = site(
        [{"chronology": {"chronologyid": 5}}, {"chronology": {"chronologyid": 6}}]
    )
    for inputs in ([first, second], [second, first]):
        with pytest.raises(ValueError, match="chronology population"):
            merge_neotoma_site_rows(inputs)


def test_identical_chronology_replay_remains_one_population() -> None:
    row = site([{"chronology": {"chronologyid": 5}}])
    result = merge_neotoma_site_rows([row, deepcopy(row)])
    assert result[0]["collectionunits"][0]["datasets"][0]["chronologies"] == [
        {"chronology": {"chronologyid": 5}}
    ]


def test_same_chronology_id_with_different_payload_is_refused() -> None:
    left = site([{"chronology": {"chronologyid": 5, "name": "A"}}])
    right = site([{"chronology": {"chronologyid": 5, "name": "B"}}])
    with pytest.raises(ValueError, match="chronology.*conflict"):
        merge_neotoma_site_rows([left, right])


def test_missing_and_empty_chronology_populations_are_distinct() -> None:
    for inputs in ([site("absent"), site([])], [site([]), site("absent")]):
        with pytest.raises(ValueError, match="chronology population"):
            merge_neotoma_site_rows(inputs)
    result = merge_neotoma_site_rows([site([]), site([])])
    assert result[0]["collectionunits"][0]["datasets"][0]["chronologies"] == []


def test_conflicting_defaults_are_refused() -> None:
    left = site([{"chronologyid": 5}, {"chronologyid": 6}])
    right = deepcopy(left)
    left["collectionunits"][0]["datasets"][0]["defaultchronology"] = 5
    right["collectionunits"][0]["datasets"][0]["defaultchronology"] = 6
    with pytest.raises(ValueError, match="default chronology"):
        merge_neotoma_site_rows([left, right])


def test_missing_chronologies_are_not_reported_as_zero() -> None:
    from bijux_pollenomics.collection.sources.neotoma.site_inventory.snapshots import (
        build_neotoma_dataset_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.site_inventory.summaries import (
        populate_neotoma_site_summary_fields,
    )

    absent, empty = site("absent"), site([])
    populate_neotoma_site_summary_fields(absent)
    populate_neotoma_site_summary_fields(empty)
    assert absent["chronology_count"] is None
    assert empty["chronology_count"] == 0
    absent_dataset = absent["collectionunits"][0]["datasets"][0]
    compact = build_neotoma_dataset_snapshot(absent_dataset)
    assert compact["chronology_count"] is None
    assert (
        build_neotoma_dataset_snapshot(compact, input_kind="compact")[
            "chronology_count"
        ]
        is None
    )


def test_download_projection_retains_unknown_chronology_population() -> None:
    from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
        build_neotoma_dataset_from_download,
    )

    site_data = {"dataset": {"datasetid": 3, "samples": []}}
    projected = build_neotoma_dataset_from_download(site_data)
    assert projected is not None and projected["chronologies"] is None
    site_data["chronologies"] = []
    projected_empty = build_neotoma_dataset_from_download(site_data)
    assert projected_empty is not None and projected_empty["chronologies"] == []


def test_chronology_order_and_identical_wrapper_replay_are_canonical() -> None:
    first = {"chronology": {"chronologyid": 5}}
    second = {"chronology": {"chronologyid": 6}}
    left, right = site([second, first, deepcopy(first)]), site([first, second])
    inputs = [left, right]
    original = deepcopy(inputs)
    forward = merge_neotoma_site_rows(inputs)
    assert forward == merge_neotoma_site_rows(reversed(inputs))
    assert inputs == original
    assert forward[0]["collectionunits"][0]["datasets"][0]["chronologies"] == [
        first,
        second,
    ]


def test_boolean_default_cannot_match_integer_identity() -> None:
    left = site([{"chronologyid": 1}])
    right = deepcopy(left)
    left["collectionunits"][0]["datasets"][0]["defaultchronology"] = True
    right["collectionunits"][0]["datasets"][0]["defaultchronology"] = 1
    with pytest.raises(ValueError, match="invalid default chronology"):
        merge_neotoma_site_rows([left, right])


def test_matching_flat_and_wrapped_chronology_preserve_same_identity() -> None:
    flat = {"chronologyid": 5, "chronology": {"modelagetype": "Calendar years BP"}}
    wrapped = {"chronology": deepcopy(flat)}
    first, second = site([flat]), site([wrapped])
    forward = merge_neotoma_site_rows([first, second])
    assert forward == merge_neotoma_site_rows([second, first])
    kept = forward[0]["collectionunits"][0]["datasets"][0]["chronologies"]
    assert len(kept) == 1


@pytest.mark.parametrize("native_id", [True, False, 0, -1, 1.0, "12_3", "", None])
@pytest.mark.parametrize("wrapped", [False, True])
def test_invalid_chronology_identity_is_unavailable(
    native_id: object, wrapped: bool
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.site_inventory.snapshots import (
        build_neotoma_dataset_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.site_inventory.summaries import (
        populate_neotoma_site_summary_fields,
    )

    payload = {"chronologyid": native_id}
    row = site([{"chronology": payload} if wrapped else payload])
    populate_neotoma_site_summary_fields(row)
    assert row["chronology_count"] is None
    assert (
        build_neotoma_dataset_snapshot(row["collectionunits"][0]["datasets"][0])[
            "chronology_count"
        ]
        is None
    )


def test_default_absent_from_complete_population_is_refused() -> None:
    row = site([{"chronologyid": 5}])
    row["collectionunits"][0]["datasets"][0]["defaultchronology"] = 7
    with pytest.raises(ValueError, match="default chronology is absent"):
        merge_neotoma_site_rows([row, deepcopy(row)])
