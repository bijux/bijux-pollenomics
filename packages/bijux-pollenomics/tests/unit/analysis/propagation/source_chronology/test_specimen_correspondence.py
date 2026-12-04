"""Specimen labels in an embedded source payload must match the projection."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.propagation.source_chronology import (
    SOURCE_NODE_CONFIG_DIGEST,
    SourceNodeContext,
    constants,
    derive_neotoma_source_chronology_nodes,
    materialize_source_chronology_nodes,
)
from bijux_pollenomics.analysis.propagation.source_chronology.identity import digest
from bijux_pollenomics.analysis.propagation.source_chronology.publication import (
    _payloads,
)
from bijux_pollenomics.collection.sources.neotoma.materialization import (
    materialize_neotoma_relational_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from bijux_pollenomics.evidence.sources.neotoma import (
    validate_neotoma_relational_materialization,
)
from bijux_pollenomics.reporting.source_chronology import (
    build_source_chronology_atlas_projection,
    validate_source_chronology_atlas_projection,
)
from tests.support.neotoma import country_decisions, download_row

from .support import BUILD, SNAPSHOT, derive, source_rows


def _derive_v5(rows: dict[str, list[dict[str, Any]]]) -> Any:
    return derive_neotoma_source_chronology_nodes(
        observations=rows["observations"],
        samples=rows["samples"],
        sites=rows["sites"],
        variables=rows["variables"],
        chronologies=rows["chronologies"],
        context=SourceNodeContext(
            config_digest=constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST,
            producer_version=constants.SPECIMEN_NODE_PRODUCER_VERSION,
            source_snapshot_id=SNAPSHOT,
            build_id=BUILD,
        ),
    )


@pytest.mark.parametrize(
    "native",
    [
        {"value": 3, "units": "NISP", "element": "charcoal", "elementtype": "charcoal"},
        {"value": 3, "units": "NISP", "element": "pollen"},
        {"value": 3, "units": "NISP", "elementtype": "pollen"},
        {"value": 3, "units": "NISP", "element": "pollen", "elementtype": None},
    ],
)
def test_present_mismatched_or_incomplete_payload_is_refused(
    native: dict[str, object],
) -> None:
    rows = source_rows()
    rows["observations"][0]["source_element"] = "pollen"
    rows["observations"][0]["source_payload"] = native
    assert len(derive(rows).nodes) == 3
    result = _derive_v5(rows)
    assert not result.nodes
    assert result.admission_refusals[0].reason_code == "inconsistent_source_projection"


def test_matching_pollen_and_wholly_absent_payload_keep_existing_posture() -> None:
    rows = source_rows()
    rows["observations"][0]["source_element"] = "pollen"
    rows["observations"][0]["source_payload"] = {
        "value": 3,
        "units": "NISP",
        "element": "pollen",
        "elementtype": "pollen",
    }
    assert len(_derive_v5(rows).nodes) == 3
    del rows["observations"][0]["source_payload"]
    assert len(_derive_v5(rows).nodes) == 3


def test_matching_source_null_remains_non_pollen() -> None:
    rows = source_rows()
    rows["observations"][0].update(
        source_element="pollen",
        source_element_type=None,
        source_payload={
            "value": 3,
            "units": "NISP",
            "element": "pollen",
            "elementtype": None,
        },
    )
    result = _derive_v5(rows)
    assert not result.nodes
    assert result.admission_refusals[0].reason_code == "non_pollen_observation"


def test_policy_identity_and_publication_use_same_epoch(tmp_path: Path) -> None:
    rows = source_rows()
    result = _derive_v5(rows)
    assert result.context.config_digest != SOURCE_NODE_CONFIG_DIGEST
    config = constants.source_node_config_payload(
        producer_version=result.context.producer_version
    )
    assert config["schema_version"] == "neotoma-source-chronology-config.v5"
    assert result.context.config_digest == constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST
    with pytest.raises(ValueError, match="in-memory-only"):
        _payloads(result)
    with pytest.raises(ValueError, match="in-memory-only"):
        materialize_source_chronology_nodes(
            result, output_root=tmp_path / "v5", allowed_output_parent=tmp_path
        )
    assert not (tmp_path / "v5").exists()
    with pytest.raises(ValueError, match="in-memory-only"):
        build_source_chronology_atlas_projection(
            result, detail_record_ids={"neotoma:site:site-SE"}
        )
    with pytest.raises(ValueError):
        SourceNodeContext(
            config_digest=SOURCE_NODE_CONFIG_DIGEST,
            producer_version=constants.SPECIMEN_NODE_PRODUCER_VERSION,
            source_snapshot_id=SNAPSHOT,
            build_id=BUILD,
        )
    with pytest.raises(ValueError):
        SourceNodeContext(
            config_digest=constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST,
            source_snapshot_id=SNAPSHOT,
            build_id=BUILD,
        )
    assert derive(deepcopy(rows)).context.config_digest == SOURCE_NODE_CONFIG_DIGEST


def test_current_map_projection_remains_on_v4_policy() -> None:
    from bijux_pollenomics.reporting.map_document.evidence_projection import neotoma

    assert neotoma.__dict__["SOURCE_NODE_CONFIG_DIGEST"] == SOURCE_NODE_CONFIG_DIGEST
    assert (
        neotoma.__dict__["SOURCE_NODE_CONFIG_DIGEST"]
        != constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST
    )


def test_rehashed_relational_materialization_cannot_hide_native_specimen_mismatch(
    tmp_path: Path,
) -> None:
    source: Any = download_row()
    source["site"]["collectionunit"]["dataset"]["samples"][0]["datum"][0]["value"] = 3
    snapshot: Any = build_neotoma_relational_snapshot(
        [source],
        source_snapshot_id=SNAPSHOT,
        build_id=BUILD,
        country_by_site_id=country_decisions([source]),
    )
    observation = next(
        row
        for row in snapshot["observations"]
        if row["source_element_type"] == "pollen"
    )
    observation["source_payload"]["elementtype"] = "charcoal"
    path = materialize_neotoma_relational_snapshot(tmp_path / "relational", snapshot)
    manifest: Any = validate_neotoma_relational_materialization(path.parent)

    def rows(surface: str) -> list[dict[str, Any]]:
        return [
            row
            for part in manifest["surfaces"][surface]["parts"]
            for row in json.loads((path.parent / part["path"]).read_bytes())["rows"]
        ]

    data = {
        "observations": rows("observations"),
        "samples": rows("samples"),
        "sites": rows("sites"),
        "variables": rows("variables"),
        "chronologies": rows("age_claims"),
    }
    assert len(derive(data).nodes) > 0
    result = _derive_v5(data)
    assert not result.nodes
    assert any(
        item.reason_code == "inconsistent_source_projection"
        for item in result.admission_refusals
    )


@pytest.mark.parametrize("rehash", [False, True])
def test_materialization_refuses_v4_nodes_relabelled_as_v5(
    tmp_path: Path, rehash: bool
) -> None:
    rows = source_rows()
    rows["observations"][0].update(
        source_element="pollen",
        source_payload={
            "value": 3,
            "units": "NISP",
            "element": "charcoal",
            "elementtype": "charcoal",
        },
    )
    legacy = derive(rows)
    atlas = build_source_chronology_atlas_projection(
        legacy, detail_record_ids={"neotoma:site:site-SE"}
    )
    v5 = SourceNodeContext(
        config_digest=constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST,
        producer_version=constants.SPECIMEN_NODE_PRODUCER_VERSION,
        source_snapshot_id=SNAPSHOT,
        build_id=BUILD,
    )
    forged = replace(legacy, context=v5)
    if rehash:
        content = forged.as_dict()
        del content["result_digest"]
        forged = replace(forged, result_digest=digest(content))
    destination = tmp_path / "unpublished"
    with pytest.raises(ValueError):
        materialize_source_chronology_nodes(
            forged, output_root=destination, allowed_output_parent=tmp_path
        )
    assert not destination.exists()
    with pytest.raises(ValueError):
        build_source_chronology_atlas_projection(
            forged, detail_record_ids={"neotoma:site:site-SE"}
        )
    with pytest.raises(ValueError):
        validate_source_chronology_atlas_projection(
            forged, atlas, detail_record_ids={"neotoma:site:site-SE"}
        )


def test_materialization_refuses_changed_result_digest(tmp_path: Path) -> None:
    result = replace(derive(source_rows()), result_digest="0" * 64)
    destination = tmp_path / "unpublished"
    with pytest.raises(ValueError):
        materialize_source_chronology_nodes(
            result, output_root=destination, allowed_output_parent=tmp_path
        )
    assert not destination.exists()


def test_refusal_only_relabel_cannot_publish_as_v5(tmp_path: Path) -> None:
    rows = source_rows()
    rows["observations"][0].update(
        source_element="charcoal",
        source_element_type="charcoal",
        source_payload={
            "value": 3,
            "units": "NISP",
            "element": "pollen",
            "elementtype": "pollen",
        },
    )
    old = derive(rows)
    current = _derive_v5(rows)
    assert not old.nodes and not current.nodes
    assert old.admission_refusals[0].reason_code == "non_pollen_observation"
    assert current.admission_refusals[0].reason_code == "inconsistent_source_projection"
    forged = replace(old, context=current.context)
    content = forged.as_dict()
    del content["result_digest"]
    forged = replace(forged, result_digest=digest(content))
    atlas = build_source_chronology_atlas_projection(old, detail_record_ids=set())
    for result in (forged, current):
        destination = tmp_path / result.result_digest
        with pytest.raises(ValueError, match="in-memory-only"):
            materialize_source_chronology_nodes(
                result, output_root=destination, allowed_output_parent=tmp_path
            )
        assert not destination.exists()
        with pytest.raises(ValueError, match="in-memory-only"):
            build_source_chronology_atlas_projection(result, detail_record_ids=set())
        with pytest.raises(ValueError, match="in-memory-only"):
            validate_source_chronology_atlas_projection(
                result, atlas, detail_record_ids=set()
            )
