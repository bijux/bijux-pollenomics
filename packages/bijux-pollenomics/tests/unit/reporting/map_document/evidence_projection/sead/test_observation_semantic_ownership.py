"""SEAD values retain their source-owned unit and dataset relationships."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics.reporting.map_document.evidence_projection.sead_records import (
    _compact_sead_observation,
)


def inputs() -> tuple[dict[str, Any], dict[str, Any]]:
    observation = {
        "observation_id": "o",
        "source_family": "sead",
        "entity_relation_id": "e",
        "country_code": "DK",
        "source_value": 1850,
        "source_value_state": "reported",
        "chronology_link": {
            "claim_count": 0,
            "eligible_claim_count": 0,
            "entity_relation_id": "e",
        },
        "event_refusal_reason_codes": ["source_classification_not_accepted"],
        "event_eligibility": "refused",
        "dimension_relation_ids": [],
        "source_semantics": {
            "dataset_semantics_id": "sead-dataset:30",
            "dataset_semantics_status": "source_native_linked",
            "value_semantics_id": "v",
            "source_unit_id": 8,
            "unit_status": "source_native_linked",
        },
    }
    relations = {
        "entity_by_id": {
            "e": {
                "site_id": 2,
                "dataset_id": 30,
                "country_code": "DK",
                "chronology_link": {"claim_ids": [], "eligible_claim_ids": []},
            }
        },
        "refusal_by_observation": {
            "o": {
                "status": "refused",
                "reason_codes": ["source_classification_not_accepted"],
            }
        },
        "taxon_by_id": {},
        "dimension_by_id": {},
        "dataset_semantic_by_id": {"sead-dataset:30": {"dataset": {"dataset_id": 30}}},
        "value_semantic_by_id": {"v": {"source_unit": {"unit_id": 8}}},
    }
    return observation, relations


def test_unit_and_dataset_are_source_owned() -> None:
    observation, relations = inputs()
    _compact_sead_observation(observation, **relations)
    bad = deepcopy(observation)
    bad["source_semantics"]["source_unit_id"] = 1
    with pytest.raises(ValueError, match="unit disagrees"):
        _compact_sead_observation(bad, **relations)
    bad_relations = deepcopy(relations)
    bad_relations["dataset_semantic_by_id"]["sead-dataset:30"]["dataset"][
        "dataset_id"
    ] = 31
    with pytest.raises(ValueError, match="dataset identity"):
        _compact_sead_observation(observation, **bad_relations)


def test_absent_unit_and_dataset_are_not_invented() -> None:
    observation, relations = inputs()
    semantics = observation["source_semantics"]
    semantics.update(
        dataset_semantics_id=None,
        dataset_semantics_status="not_exposed_by_relation",
        value_semantics_id=None,
        source_unit_id=None,
        unit_status="not_exposed_by_relation",
    )
    relations["dataset_semantic_by_id"].clear()
    observation["source_value"] = None
    observation["source_value_state"] = "source_null"
    _compact_sead_observation(observation, **relations)
    semantics["source_unit_id"] = 8
    with pytest.raises(ValueError, match="absent source unit"):
        _compact_sead_observation(observation, **relations)


@pytest.mark.parametrize("status", ["unavailable", "unresolved", "source_native"])
def test_linked_dataset_requires_a_linked_status(status: str) -> None:
    observation, relations = inputs()
    observation["source_semantics"]["dataset_semantics_status"] = status
    with pytest.raises(ValueError, match="dataset semantics identity and status"):
        _compact_sead_observation(observation, **relations)


@pytest.mark.parametrize(
    ("owner_kind", "owner_id"),
    [
        ("analysis_entity", 21),
        ("physical_sample", 22),
        ("sample_group", 23),
        ("analysis_value", 24),
    ],
)
def test_existing_dimension_relation_must_belong_to_observation(
    owner_kind: str, owner_id: int
) -> None:
    observation, relations = inputs()
    observation.update(
        source_table="tbl_analysis_taxon_counts",
        source_record_id="25",
        source_row={"analysis_value_id": 24},
        dimension_relation_ids=["owned-dimension"],
    )
    relations["entity_by_id"]["e"].update(
        analysis_entity_id=21,
        physical_sample_id=22,
        sample_group_id=23,
    )
    relation = {"owner_kind": owner_kind, "owner_id": owner_id}
    relations["dimension_by_id"]["owned-dimension"] = relation
    _, _, refs = _compact_sead_observation(observation, **relations)
    assert refs[1] == ("owned-dimension",)

    # The foreign dimension still exists and leaves the linked row count unchanged.
    relation["owner_id"] = 30
    with pytest.raises(ValueError, match="dimension relation owner"):
        _compact_sead_observation(observation, **relations)


@pytest.mark.parametrize(
    ("source_table", "source_id", "owner_kind"),
    [
        ("tbl_analysis_values", 24, "analysis_value"),
        ("tbl_measured_values", 25, "measured_value"),
    ],
)
def test_value_dimension_rejects_foreign_owner(
    source_table: str, source_id: int, owner_kind: str
) -> None:
    observation, relations = inputs()
    observation.update(
        source_table=source_table,
        source_record_id=str(source_id),
        dimension_relation_ids=["dim"],
    )
    relations["entity_by_id"]["e"].update(
        analysis_entity_id=21, physical_sample_id=22, sample_group_id=23
    )
    relations["dimension_by_id"]["dim"] = {
        "owner_kind": owner_kind,
        "owner_id": source_id,
    }
    _, _, refs = _compact_sead_observation(observation, **relations)
    assert refs[1] == ("dim",)
    relations["dimension_by_id"]["dim"]["owner_id"] = source_id + 1
    with pytest.raises(ValueError, match="dimension relation owner"):
        _compact_sead_observation(observation, **relations)


@pytest.mark.parametrize("owner_kind", ["analysis_value", "measured_value"])
@pytest.mark.parametrize("sites", [{}, {"2": {"d"}, "3": {"d"}}])
def test_value_dimension_requires_unique_referenced_site(owner_kind, sites) -> None:
    from types import SimpleNamespace
    from typing import cast

    from bijux_pollenomics.reporting.map_document.evidence_projection.sead.models import (
        RelationIndex,
    )
    from bijux_pollenomics.reporting.map_document.evidence_projection.sead.observations import (
        _assign_owned_dimensions,
    )

    relations = cast(
        RelationIndex,
        SimpleNamespace(
            site_by_owner={
                "analysis_entity_id": {},
                "physical_sample_id": {},
                "sample_group_id": {},
            },
            dimension_by_id={
                "d": {
                    "owner_kind": owner_kind,
                    "owner_id": 8,
                    "source_table": f"tbl_{owner_kind}_dimensions",
                    "source_row": {f"{owner_kind}_id": 8},
                }
            },
        ),
    )
    with pytest.raises(ValueError, match="unique governed observation site"):
        _assign_owned_dimensions(relations, sites, set())


def test_value_dimension_refuses_foreign_native_source_and_cross_site_owner() -> None:
    from types import SimpleNamespace
    from typing import cast

    from bijux_pollenomics.reporting.map_document.evidence_projection.sead.models import (
        RelationIndex,
    )
    from bijux_pollenomics.reporting.map_document.evidence_projection.sead.observations import (
        _assign_owned_dimensions,
    )

    original = {
        "owner_kind": "analysis_value",
        "owner_id": 8,
        "source_table": "tbl_analysis_value_dimensions",
        "source_row": {"analysis_value_id": 8},
    }
    relations = cast(
        RelationIndex,
        SimpleNamespace(
            site_by_owner={
                "analysis_entity_id": {},
                "physical_sample_id": {},
                "sample_group_id": {},
            },
            dimension_by_id={"d": deepcopy(original)},
        ),
    )
    relations.dimension_by_id["d"]["source_row"]["analysis_value_id"] = 9
    with pytest.raises(ValueError, match="source owner differs"):
        _assign_owned_dimensions(relations, {"2": {"d"}}, set())
    relations.dimension_by_id["d"] = deepcopy(original)
    relations.dimension_by_id["other"] = deepcopy(original)
    with pytest.raises(ValueError, match="owner crosses governed sites"):
        _assign_owned_dimensions(relations, {"2": {"d"}, "3": {"other"}}, set())


def test_available_entity_dataset_cannot_be_silently_withheld() -> None:
    observation, relations = inputs()
    observation["source_semantics"].update(
        dataset_semantics_id=None, dataset_semantics_status="not_exposed_by_relation"
    )
    with pytest.raises(ValueError, match="available entity dataset semantics"):
        _compact_sead_observation(observation, **relations)
    relations["dataset_semantic_by_id"].clear()
    _compact_sead_observation(observation, **relations)
