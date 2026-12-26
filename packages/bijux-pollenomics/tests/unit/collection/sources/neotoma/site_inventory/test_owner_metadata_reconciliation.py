"""Source-owner metadata must not depend on endpoint or download order."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.site_inventory.merging import (
    merge_neotoma_site_rows,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
    build_neotoma_dataset_from_download,
)


def site(name="Example", water=1, dataset_id=3):
    return {
        "siteid": 1,
        "sitename": name,
        "collectionunits": [
            {
                "collectionunitid": 2,
                "waterdepth": water,
                "datasets": [
                    {"datasetid": dataset_id, "samples": [], "chronologies": []}
                ],
            }
        ],
    }


def source(outer_doi, inner_doi, chronology=None):
    return {
        "siteid": 1,
        "dataset": {"datasetid": 3, "doi": outer_doi},
        "collectionunit": {
            "collectionunitid": 2,
            "dataset": {"datasetid": 3, "doi": inner_doi},
            "chronologies": [] if chronology is None else [chronology],
        },
    }


@pytest.mark.parametrize("field", ["sitename", "waterdepth"])
@pytest.mark.parametrize("reverse", [False, True])
def test_site_and_unit_conflicts_are_refused_in_both_orders(field, reverse):
    left, right = site(dataset_id=3), site(dataset_id=4)
    if field == "sitename":
        right["sitename"] = "Another site"
    else:
        right["collectionunits"][0]["waterdepth"] = 2
    pair = [left, right]
    if reverse:
        pair.reverse()
    original = deepcopy(pair)
    with pytest.raises(ValueError, match=field):
        merge_neotoma_site_rows(pair)
    assert pair == original


@pytest.mark.parametrize("reverse", [False, True])
def test_complementary_site_and_unit_fields_survive_both_orders(reverse):
    left, right = site(name=None, water=None, dataset_id=3), site(dataset_id=4)
    rows = [left, right]
    if reverse:
        rows.reverse()
    result = merge_neotoma_site_rows(rows)[0]
    assert result["sitename"] == "Example"
    assert result["collectionunits"][0]["waterdepth"] == 1


def test_doi_sets_compare_without_order_and_preserve_one_source_value():
    projected = build_neotoma_dataset_from_download(
        source(["10/example-b", "10/example-a"], ["10/example-a", "10/example-b"])
    )
    assert set(projected["doi"]) == {"10/example-a", "10/example-b"}


def test_doi_complement_and_conflict_are_explicit():
    assert build_neotoma_dataset_from_download(source(["10/a"], None))["doi"] == [
        "10/a"
    ]
    assert build_neotoma_dataset_from_download(source(None, ["10/a"]))["doi"] == [
        "10/a"
    ]
    with pytest.raises(ValueError, match="doi"):
        build_neotoma_dataset_from_download(source(["10/a"], ["10/b"]))
    with pytest.raises(ValueError, match="doi"):
        build_neotoma_dataset_from_download(source([], ["10/b"]))


def test_wrapper_and_nested_chronology_identity_must_agree():
    valid = {"chronologyid": 5, "chronology": {"chronologyid": 5}}
    bad = {"chronologyid": 5, "chronology": {"chronologyid": 6}}
    assert build_neotoma_dataset_from_download(source([], [], valid))[
        "chronologies"
    ] == [valid]
    with pytest.raises(ValueError, match="chronology"):
        build_neotoma_dataset_from_download(source([], [], bad))


def test_projection_preserves_selected_doi_order_and_input():
    row = source(["10/a", "10/b"], ["10/b", "10/a"])
    original = deepcopy(row)
    assert build_neotoma_dataset_from_download(row)["doi"] == ["10/b", "10/a"]
    assert row == original


def test_doi_claim_without_its_owner_and_malformed_list_are_refused():
    missing_owner = source(["10/a"], None)
    del missing_owner["dataset"]["datasetid"]
    with pytest.raises(ValueError, match="source owner"):
        build_neotoma_dataset_from_download(missing_owner)
    malformed = source(None, "10/a")
    with pytest.raises(ValueError, match="doi"):
        build_neotoma_dataset_from_download(malformed)


@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_dataset_doi_sets_preserve_source_and_refuse_disagreement(reverse):
    left, right = site(dataset_id=3), site(dataset_id=3)
    left["collectionunits"][0]["datasets"][0]["doi"] = ["10/b", "10/a"]
    right["collectionunits"][0]["datasets"][0]["doi"] = ["10/a", "10/b"]
    rows = [left, right]
    if reverse:
        rows.reverse()
    value = merge_neotoma_site_rows(rows)[0]["collectionunits"][0]["datasets"][0]["doi"]
    assert value == ["10/a", "10/b"]
    right["collectionunits"][0]["datasets"][0]["doi"] = ["10/c"]
    with pytest.raises(ValueError, match="doi"):
        merge_neotoma_site_rows(rows)


def test_single_site_inventory_refuses_conflicting_chronology_wrapper():
    row = site()
    row["collectionunits"][0]["datasets"][0]["chronologies"] = [
        {"chronologyid": 5, "chronology": {"chronologyid": 6}}
    ]
    with pytest.raises(ValueError, match="chronology"):
        merge_neotoma_site_rows([row])


@pytest.mark.parametrize("field", ["handle", "collectiondevice", "location", "notes"])
@pytest.mark.parametrize("reverse", [False, True])
def test_conflicting_unit_owned_metadata_is_refused(field, reverse):
    left, right = site(dataset_id=3), site(dataset_id=4)
    left["collectionunits"][0][field] = "A"
    right["collectionunits"][0][field] = "B"
    rows = [left, right]
    if reverse:
        rows.reverse()
    with pytest.raises(ValueError, match=field):
        merge_neotoma_site_rows(rows)


@pytest.mark.parametrize("reverse", [False, True])
def test_dataset_metadata_conflict_is_refused_and_missing_field_is_completed(reverse):
    left, right = site(dataset_id=3), site(dataset_id=3)
    a = left["collectionunits"][0]["datasets"][0]
    b = right["collectionunits"][0]["datasets"][0]
    b["datasetname"] = "Native dataset"
    rows = [left, right]
    if reverse:
        rows.reverse()
    result = merge_neotoma_site_rows(rows)[0]["collectionunits"][0]["datasets"][0]
    assert result["datasetname"] == "Native dataset"
    a["datasetname"] = "Different dataset"
    with pytest.raises(ValueError, match="datasetname"):
        merge_neotoma_site_rows(rows)


def test_zero_water_depth_is_not_missing():
    left, right = site(water=0, dataset_id=3), site(water=1, dataset_id=4)
    with pytest.raises(ValueError, match="waterdepth"):
        merge_neotoma_site_rows([left, right])


@pytest.mark.parametrize("reverse", [False, True])
def test_same_native_id_with_legacy_decimal_encoding_is_not_a_second_owner(reverse):
    first, second = site(dataset_id=3), site(dataset_id="03")
    second["collectionunits"][0]["collectionunitid"] = "02"
    rows = [first, second]
    if reverse:
        rows.reverse()
    result = merge_neotoma_site_rows(rows)[0]
    assert len(result["collectionunits"]) == 1
    unit = result["collectionunits"][0]
    assert unit["collectionunitid"] == 2
    assert len(unit["datasets"]) == 1
    assert unit["datasets"][0]["datasetid"] == 3


def test_invalid_native_unit_owner_cannot_form_a_distinct_record():
    bad = site()
    bad["collectionunits"][0]["collectionunitid"] = True
    with pytest.raises(ValueError, match="owner identity"):
        merge_neotoma_site_rows([site(dataset_id=4), bad])


@pytest.mark.parametrize("surface", ["unit", "dataset"])
def test_duplicate_native_owner_within_one_source_row_is_refused(surface):
    row = site()
    unit = row["collectionunits"][0]
    if surface == "unit":
        duplicate = deepcopy(unit)
        duplicate["waterdepth"] = 2
        row["collectionunits"].append(duplicate)
    else:
        duplicate = deepcopy(unit["datasets"][0])
        duplicate["datasetname"] = "Different source claim"
        unit["datasets"].append(duplicate)
    with pytest.raises(ValueError, match="duplicate"):
        merge_neotoma_site_rows([row])


def test_conflicting_site_geopolitical_metadata_is_not_discarded():
    left, right = site(dataset_id=3), site(dataset_id=4)
    left["geopolitical"] = ["Sweden", "Skåne"]
    right["geopolitical"] = ["Sweden", "Halland"]
    for rows in ([left, right], [right, left]):
        with pytest.raises(ValueError, match="geopolitical"):
            merge_neotoma_site_rows(rows)


@pytest.mark.parametrize("field", ["datasetname", "datasettype", "datasetnotes"])
def test_dataset_metadata_from_both_paths_is_reconciled(field):
    row = source([], [])
    outer = row["dataset"]
    inner = row["collectionunit"]["dataset"]
    outer[field] = "source value"
    assert build_neotoma_dataset_from_download(row)[field] == "source value"
    inner[field] = "source value"
    assert build_neotoma_dataset_from_download(row)[field] == "source value"
    inner[field] = "different value"
    with pytest.raises(ValueError, match=field):
        build_neotoma_dataset_from_download(row)
    outer[field], inner[field] = inner[field], outer[field]
    with pytest.raises(ValueError, match=field):
        build_neotoma_dataset_from_download(row)


def test_unbound_outer_dataset_metadata_is_not_adopted():
    row = source([], [])
    row["dataset"] = {"datasetname": "unbound"}
    with pytest.raises(ValueError, match="owner is unavailable"):
        build_neotoma_dataset_from_download(row)


def test_opaque_and_native_owner_tokens_do_not_alias():
    row = site()
    row["collectionunits"][0]["datasets"] = [
        {"datasetid": "native:3"},
        {"datasetid": 3},
        {"datasetid": 3.0},
    ]
    result = merge_neotoma_site_rows([row])
    assert len(result[0]["collectionunits"][0]["datasets"]) == 3


@pytest.mark.parametrize("token", [0, -1, 1.5, "opaque"])
def test_legacy_owner_tokens_remain_distinct_from_native_owners(token):
    row = site()
    row["collectionunits"][0]["datasets"] = [
        {"datasetid": token},
        {"datasetid": 1},
    ]
    assert len(merge_neotoma_site_rows([row])[0]["collectionunits"][0]["datasets"]) == 2


@pytest.mark.parametrize("token", [True, float("nan"), float("inf"), float("-inf")])
def test_ambiguous_or_nonfinite_owner_tokens_are_refused(token):
    row = site(dataset_id=token)
    with pytest.raises(ValueError):
        merge_neotoma_site_rows([row])


@pytest.mark.parametrize("outer_samples", [[{"sampleid": 10}], [{"sampleid": 11}]])
def test_nested_dataset_owns_sample_population_when_fallback_exists(outer_samples):
    row = source([], [])
    row["dataset"]["samples"] = outer_samples
    row["collectionunit"]["dataset"]["samples"] = [{"sampleid": 10}]
    assert build_neotoma_dataset_from_download(row)["samples"] == [{"sampleid": 10}]


def test_outer_dataset_supplies_samples_when_nested_dataset_is_absent():
    row = source([], [])
    row["dataset"]["samples"] = [{"sampleid": 11}]
    del row["collectionunit"]["dataset"]
    assert build_neotoma_dataset_from_download(row)["samples"] == [{"sampleid": 11}]
