"""Dossier records preserve source owners and separate unavailable outcomes."""

from copy import deepcopy
import json
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_dossiers.records import (
    build_dossiers,
)
from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
    register_records,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import SCHEMA


def inputs() -> tuple[
    Any, dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]
]:
    sites = [
        {
            "site_id": f"neotoma:site:{i}",
            "source_site_id": i,
            "country_code": "SE" if i != 2 else "UNASSIGNED",
        }
        for i in (1, 2, 3)
    ]
    units = [
        {
            "site_id": f"neotoma:site:{site}",
            "collection_unit_id": f"neotoma:collection-unit:{unit}",
            "country_code": "UNASSIGNED" if site == 2 else "SE",
        }
        for site, unit in ((1, 1), (1, 2), (2, 3), (3, 4))
    ]
    datasets = [
        {**u, "dataset_id": f"neotoma:dataset:{i}"} for i, u in enumerate(units, 1)
    ]
    sample_owners = [
        {**d, "sample_id": f"neotoma:sample:{i}"} for i, d in enumerate(datasets[:3], 1)
    ]
    screen = [
        {
            **s,
            "screen_status": "necessary_candidate" if i == 1 else "refused",
            "lra_admission_status": "refused",
            "reason_codes": [],
            "owned_comparable_age_claim_ids": ["age:1"] if i == 1 else [],
        }
        for i, s in enumerate(sample_owners, 1)
    ]
    register = reconcile_register(sites, units, datasets, sample_owners, screen, {2})
    metadata = {
        b"bijux.source_register": json.dumps(
            {
                "schema_version": "swedish-source-register.v2",
                "source_partition": "neotoma",
            }
        ).encode()
    }
    table = pa.Table.from_pylist(
        register_records(register), schema=SCHEMA.with_metadata(metadata)
    )
    samples = [
        {
            **s,
            "source_use_status": "blocked" if i == 3 else "permitted",
            "reader_count_candidate_rows": 1,
        }
        for i, s in enumerate(sample_owners, 1)
    ]
    profile = {
        "samples": samples,
        "sites": [{"site_id": s["site_id"]} for s in sites[:2]],
    }
    historical = {
        "source_age_rows": [],
        "window_witnesses": [
            {
                **sample_owners[0],
                "chronology_id": "model:1",
                "window": 0,
                "historical_count": 1,
                "positive_direct_witness": True,
            }
        ],
        "sites": [],
    }
    access = {
        "authorities": {"neotoma:dataset:1": {}, "neotoma:dataset:2": {}},
        "refusals": {"neotoma:dataset:3": "count_refused"},
    }
    comparisons = [
        {
            "native_dataset_id": 1,
            "source_profile_key": "example:1",
            "native_site_id": 1,
            "native_collection_unit_id": 1,
            "native_chronology_id": 7,
            "declared_grid_ids": ["830"],
            "literal_panel": ["literal"],
            "static_radius_m": 10,
            "all_matching_workbook_radius_associations": [
                {"metadata_site_name": "example"}
            ],
            "all_original_geometry_protocol_candidates": [],
        }
    ]
    return table, profile, historical, access, comparisons


def test_complete_register_and_distinct_refusals() -> None:
    table, profile, historical, access, comparisons = inputs()
    sites = build_dossiers(table, profile, historical, access, comparisons)
    assert len(sites) == 3
    assert len(sites[0]["dataset_timeline"]) == 2
    assert sites[0]["historical_source_witnesses"][0]["historical_count"] == 1
    assert sites[0]["published_model_contexts"][0]["declared_grid_ids"] == ["830"]
    assert sites[1]["dataset_timeline"][0]["count_candidate_samples"] is None
    assert sites[1]["dataset_timeline"][0]["chronology_source_status"] == "refused"
    assert sites[1]["planned_products"][0]["status"] == "source_use_refused"
    assert sites[1]["planned_products"][1]["status"] == "pending_analysis"
    assert sites[2]["registered_samples"] == 0
    assert (
        sites[2]["planned_products"][0]["status"] == "unavailable_no_registered_samples"
    )
    assert (
        sites[2]["dataset_timeline"][0]["count_source_status"]
        == "unavailable_no_registered_samples"
    )
    assert all(
        x["cross_scale"]["subtraction"] == "refused_missing_comparability_evidence"
        for x in sites
    )


def test_blocked_dataset_with_empty_sibling_is_not_partly_available() -> None:
    table, profile, historical, access, comparisons = inputs()
    rows = table.to_pylist()
    site = next(
        row
        for row in rows
        if row["entity_kind"] == "site" and row["site_id"] == "neotoma:site:2"
    )
    site_fields = (
        "site_id",
        "source_site_id",
        "country_code",
        "query_member",
        "source_name",
        "source_geopolitical",
        "country_decision_method",
        "country_decision_status",
        "country_ambiguity_reason",
        "boundary_version",
        "source_label_sweden",
    )
    for row in rows:
        if (
            row["entity_kind"] in {"collection_unit", "dataset"}
            and row["site_id"] == "neotoma:site:3"
        ):
            row.update({key: site[key] for key in site_fields})
    rows = [
        row
        for row in rows
        if not (row["entity_kind"] == "site" and row["site_id"] == "neotoma:site:3")
    ]
    result = build_dossiers(
        pa.Table.from_pylist(rows, schema=table.schema),
        profile,
        historical,
        access,
        comparisons,
    )
    blocked = next(row for row in result if row["site_id"] == "neotoma:site:2")
    assert {row["count_source_status"] for row in blocked["dataset_timeline"]} == {
        "blocked",
        "unavailable_no_registered_samples",
    }
    assert blocked["planned_products"][0]["status"] == "source_use_refused"


def test_permitted_and_blocked_sampled_datasets_are_partly_available() -> None:
    table, profile, historical, access, comparisons = inputs()
    profile["samples"][1]["source_use_status"] = "blocked"
    del access["authorities"]["neotoma:dataset:2"]
    access["refusals"]["neotoma:dataset:2"] = "count_refused"
    result = build_dossiers(table, profile, historical, access, comparisons)
    site = next(row for row in result if row["site_id"] == "neotoma:site:1")
    assert {row["count_source_status"] for row in site["dataset_timeline"]} == {
        "permitted",
        "blocked",
    }
    assert (
        site["planned_products"][0]["status"]
        == "partly_available_source_use_refused_for_some_datasets"
    )


def test_empty_site_stays_unavailable_even_with_profile_summary() -> None:
    table, profile, historical, access, comparisons = inputs()
    profile["sites"].append(
        {
            "site_id": "neotoma:site:3",
            "depth_panel_status": "source_labelled_observations",
        }
    )
    site = build_dossiers(table, profile, historical, access, comparisons)[2]
    assert site["planned_products"][0]["status"] == "unavailable_no_registered_samples"


def test_foreign_sample_or_model_owner_is_refused() -> None:
    table, profile, historical, access, comparisons = inputs()
    altered = deepcopy(profile)
    altered["samples"][0]["site_id"] = "neotoma:site:2"
    with pytest.raises(ValueError, match="owner"):
        build_dossiers(table, altered, historical, access, comparisons)
    comparisons[0]["native_collection_unit_id"] = 3
    with pytest.raises(ValueError, match="foreign unit"):
        build_dossiers(table, profile, historical, access, comparisons)


def test_repeated_published_context_is_refused() -> None:
    table, profile, historical, access, comparisons = inputs()
    comparisons.append(deepcopy(comparisons[0]))
    with pytest.raises(ValueError, match="missing or repeated"):
        build_dossiers(table, profile, historical, access, comparisons)


def test_published_grid_name_match_remains_unresolved() -> None:
    table, profile, historical, access, comparisons = inputs()
    profile["sites"][0]["source_site_names"] = ["Kassjön"]
    features = [
        {
            "id": "937075:KAS",
            "properties": {
                "name": "Kassjön",
                "source_grid_label": "1186",
                "source_window_count": 15,
            },
        },
        {
            "id": "neotoma:1:1:1",
            "properties": {
                "name": "different label",
                "cross_provider_link": "unresolved",
            },
        },
    ]
    dossier = build_dossiers(
        table, profile, historical, access, comparisons, atlas_features=features
    )[0]
    assert dossier["published_atlas_candidates"][0]["source_grid_label"] == "1186"
    assert (
        dossier["published_atlas_candidates"][0]["identity_status"]
        == "name_only_candidate_identity_unresolved"
    )
    assert (
        dossier["published_atlas_candidates"][1]["identity_status"]
        == "exact_native_owner_chain"
    )
    assert (
        dossier["cross_scale"]["subtraction"]
        == "refused_missing_comparability_evidence"
    )


def test_sampled_site_cannot_lose_its_profile_summary() -> None:
    table, profile, historical, access, comparisons = inputs()
    profile["sites"] = profile["sites"][1:]
    with pytest.raises(ValueError, match="profile sites"):
        build_dossiers(table, profile, historical, access, comparisons)


def test_unresolved_native_chronology_retains_registered_owner() -> None:
    table, profile, historical, access, comparisons = inputs()
    historical["source_age_rows"].append(
        {
            "sample_id": "neotoma:sample:1",
            "native_age_ordinal": 0,
            "status": "unresolved_native_chronology_identity",
            "source_age": {"chronologyid": None},
        }
    )
    age = build_dossiers(table, profile, historical, access, comparisons)[0][
        "source_age_claims"
    ][0]
    assert age["status"] == "unresolved_native_chronology_identity"
    assert age["dataset_id"] == "neotoma:dataset:1"
    assert age["site_id"] == "neotoma:site:1"
