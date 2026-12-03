"""Source-key precision must survive site, dataset and citation joins."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, fields

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.bibliography_projection import (
    project_site_bibliography,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_projection import (
    SeadChronologyProjection,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.site_projection import (
    apply_site_inventory_projection,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.lookups import (
    build_lookup_index,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.relations import (
    build_relation_index,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.source_tables import (
    SeadInventorySourceRows,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.values import (
    parse_optional_int,
    parse_required_int,
)


def _source() -> SeadInventorySourceRows:
    source = SeadInventorySourceRows(
        **{field.name: [] for field in fields(SeadInventorySourceRows)}
    )
    first, second = "9007199254740992", "9007199254740993"
    source.sample_groups.extend(
        [
            {"sample_group_id": first, "site_id": 1},
            {"sample_group_id": second, "site_id": 2},
        ]
    )
    source.physical_samples.extend(
        [
            {"physical_sample_id": 11, "sample_group_id": first},
            {"physical_sample_id": 12, "sample_group_id": second},
        ]
    )
    source.analysis_entities.extend(
        [
            {"analysis_entity_id": 21, "physical_sample_id": 11, "dataset_id": first},
            {"analysis_entity_id": 22, "physical_sample_id": 12, "dataset_id": second},
        ]
    )
    source.datasets.extend(
        [
            {
                "dataset_id": first,
                "dataset_name": "first native dataset",
                "biblio_id": first,
            },
            {
                "dataset_id": second,
                "dataset_name": "second native dataset",
                "biblio_id": second,
            },
        ]
    )
    source.bibliography_rows.extend(
        [
            {"biblio_id": first, "title": "first native citation"},
            {"biblio_id": second, "title": "second native citation"},
        ]
    )
    source.site_references.extend(
        [
            {"site_reference_id": 1, "site_id": 1, "biblio_id": first},
            {"site_reference_id": 2, "site_id": 2, "biblio_id": second},
        ]
    )
    return source


def test_adjacent_large_keys_keep_each_physical_sample_with_its_native_site() -> None:
    source = _source()
    before = deepcopy(asdict(source))
    relations = build_relation_index(source)
    assert relations.site_by_physical_sample == {11: 1, 12: 2}
    assert relations.datasets_by_site == {1: {9007199254740992}, 2: {9007199254740993}}
    assert asdict(source) == before


def test_adjacent_large_citation_keys_never_attach_another_sites_reference() -> None:
    source = _source()
    before = deepcopy(asdict(source))
    relations, lookups = build_relation_index(source), build_lookup_index(source)
    chronology = SeadChronologyProjection(
        **{field.name: {} for field in fields(SeadChronologyProjection)}
    )
    bibliography = project_site_bibliography(source, relations, lookups, chronology)
    assert lookups.dataset_name_by_id == {
        9007199254740992: "first native dataset",
        9007199254740993: "second native dataset",
    }
    assert {row["title"] for row in bibliography.bibliography_rows_by_site[1]} == {
        "first native citation"
    }
    assert {row["title"] for row in bibliography.bibliography_rows_by_site[2]} == {
        "second native citation"
    }
    assert asdict(source) == before


def test_sample_group_citations_keep_each_native_reference_identity() -> None:
    source = _source()
    source.sample_group_references.extend(
        [
            {
                "sample_group_reference_id": identity,
                "sample_group_id": "9007199254740992",
                "biblio_id": "9007199254740992",
            }
            for identity in (901, 902)
        ]
    )
    before = deepcopy(asdict(source))
    chronology = SeadChronologyProjection(
        **{field.name: {} for field in fields(SeadChronologyProjection)}
    )
    result = project_site_bibliography(
        source, build_relation_index(source), build_lookup_index(source), chronology
    )
    references = [
        row
        for row in result.bibliography_rows_by_site[1]
        if row["source_kind"] == "sample_group_reference"
    ]
    assert {row["source_record_id"] for row in references} == {901, 902}
    assert len(references) == 2
    assert {row["source_sample_group_id"] for row in references} == {9007199254740992}
    sites: list[dict[str, object]] = [{"site_id": 1}]
    apply_site_inventory_projection(
        sites,
        relations=build_relation_index(source),
        lookups=build_lookup_index(source),
        chronology=chronology,
        bibliography=result,
    )
    assert sites[0]["reference_count"] == len(result.bibliography_rows_by_site[1])
    assert sites[0]["bibliography_rows"] == result.bibliography_rows_by_site[1]
    assert asdict(source) == before
    source.sample_group_references.reverse()
    reversed_result = project_site_bibliography(
        source, build_relation_index(source), build_lookup_index(source), chronology
    )
    assert reversed_result.bibliography_rows_by_site == result.bibliography_rows_by_site


@pytest.mark.parametrize("identity", [None, True, 0, "1.5"])
def test_sample_group_citation_without_valid_reference_identity_is_refused(
    identity: object,
) -> None:
    source = _source()
    source.sample_group_references.append(
        {
            "sample_group_reference_id": identity,
            "sample_group_id": "9007199254740992",
            "biblio_id": "9007199254740992",
        }
    )
    before = deepcopy(asdict(source))
    chronology = SeadChronologyProjection(
        **{field.name: {} for field in fields(SeadChronologyProjection)}
    )
    with pytest.raises(ValueError):
        project_site_bibliography(
            source, build_relation_index(source), build_lookup_index(source), chronology
        )
    assert asdict(source) == before


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("second_id", [901, "0901"])
@pytest.mark.parametrize("same_owner", [False, True])
def test_duplicate_sample_group_reference_identity_refuses_before_site_mutation(
    reverse: bool, second_id: object, same_owner: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory import service

    source = _source()
    source.sample_group_references.extend(
        [
            {
                "sample_group_reference_id": 901,
                "sample_group_id": "9007199254740992",
                "biblio_id": "9007199254740992",
            },
            {
                "sample_group_reference_id": second_id,
                "sample_group_id": "9007199254740992"
                if same_owner
                else "9007199254740993",
                "biblio_id": "9007199254740992" if same_owner else "9007199254740993",
            },
        ]
    )
    if reverse:
        source.sample_group_references.reverse()
    before = deepcopy(asdict(source))
    sites: list[dict[str, object]] = [{"site_id": 1}, {"site_id": 2}]
    original_sites = deepcopy(sites)
    monkeypatch.setattr(
        service, "load_inventory_source_rows", lambda *_args, **_kwargs: source
    )
    with pytest.raises(
        ValueError,
        match="Duplicate SEAD tbl_sample_group_references.sample_group_reference_id: 901",
    ):
        service.populate_sead_site_inventory_from_reader(sites, reader=None)  # type: ignore[arg-type]
    assert sites == original_sites
    assert asdict(source) == before


@pytest.mark.parametrize("invalid", [True, 1.4, "1.4", 0])
def test_invalid_native_sample_key_refuses_instead_of_reassigning_ownership(
    invalid: object,
) -> None:
    source = _source()
    source.sample_groups[0]["sample_group_id"] = invalid
    with pytest.raises(ValueError):
        build_relation_index(source)


@pytest.mark.parametrize("invalid", [True, 1.4, "1.4", 0])
def test_invalid_native_bibliography_key_refuses_instead_of_matching_a_citation(
    invalid: object,
) -> None:
    source = _source()
    source.datasets[0]["biblio_id"] = invalid
    with pytest.raises(ValueError):
        build_lookup_index(source)


def test_nullable_dataset_reference_stays_absent_and_numeric_parsers_are_unchanged() -> (
    None
):
    source = _source()
    source.datasets[0]["biblio_id"] = None
    lookups = build_lookup_index(source)
    assert lookups.dataset_reference_by_id[9007199254740992] == {}
    assert lookups.dataset_bibliography_id_by_id[9007199254740992] is None
    assert source.datasets[0]["biblio_id"] is None
    assert parse_optional_int(1.4) == 1
    assert parse_required_int(0) == 0
