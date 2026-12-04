"""Source-owned taxon and ecology labels must match their native payload."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.propagation.source_chronology import (
    SourceNodeContext,
    constants,
    derive_neotoma_source_chronology_nodes,
    materialize_source_chronology_nodes,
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


def _derive(rows: dict[str, list[dict[str, Any]]], *, version: str, config: str) -> Any:
    return derive_neotoma_source_chronology_nodes(
        observations=rows["observations"],
        samples=rows["samples"],
        sites=rows["sites"],
        variables=rows["variables"],
        chronologies=rows["chronologies"],
        context=SourceNodeContext(
            config_digest=config,
            producer_version=version,
            source_snapshot_id=SNAPSHOT,
            build_id=BUILD,
        ),
    )


def _source() -> dict[str, list[dict[str, Any]]]:
    rows = source_rows()
    rows["observations"][0].update(
        source_element="pollen",
        source_payload={
            "value": 3,
            "units": "NISP",
            "element": "pollen",
            "elementtype": "pollen",
            "taxonid": 1,
            "variablename": "Abies",
            "ecologicalgroup": "TRSH",
        },
    )
    return rows


def _v6(rows: dict[str, list[dict[str, Any]]]) -> Any:
    return _derive(
        rows,
        version=constants.IDENTITY_NODE_PRODUCER_VERSION,
        config=constants.IDENTITY_SOURCE_NODE_CONFIG_DIGEST,
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("taxonid", 2),
        ("taxonid", "1"),
        ("taxonid", 1.0),
        ("taxonid", True),
        ("variablename", "Betula"),
        ("ecologicalgroup", "APTR"),
    ],
)
def test_v6_refuses_contradiction_that_v4_and_v5_accept(
    field: str, value: object
) -> None:
    rows = _source()
    rows["observations"][0]["source_payload"][field] = value
    assert derive(rows).reconciliation.eligible_observation_count == 1
    assert (
        _derive(
            rows,
            version=constants.SPECIMEN_NODE_PRODUCER_VERSION,
            config=constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST,
        ).reconciliation.eligible_observation_count
        == 1
    )
    result = _v6(rows)
    assert not result.nodes
    assert result.admission_refusals[0].reason_code == "inconsistent_source_projection"


@pytest.mark.parametrize("field", ["taxonid", "variablename", "ecologicalgroup"])
def test_v6_refuses_missing_native_identity_key(field: str) -> None:
    rows = _source()
    del rows["observations"][0]["source_payload"][field]
    result = _v6(rows)
    assert not result.nodes
    assert result.admission_refusals[0].reason_code == "inconsistent_source_projection"


@pytest.mark.parametrize(
    "field", ["source_taxon_id", "source_reported_name", "source_ecological_group"]
)
def test_v6_refuses_missing_projected_identity_key(field: str) -> None:
    rows = _source()
    del rows["observations"][0][field]
    assert derive(rows).reconciliation.eligible_observation_count == 1
    result = _v6(rows)
    assert not result.nodes
    assert result.admission_refusals[0].reason_code == "inconsistent_source_projection"


@pytest.mark.parametrize(
    ("native", "projected"),
    [
        ("taxonid", "source_taxon_id"),
        ("variablename", "source_reported_name"),
        ("ecologicalgroup", "source_ecological_group"),
    ],
)
def test_v6_preserves_unverified_absence_and_null_variable_enrichment(
    native: str, projected: str
) -> None:
    rows = _source()
    assert len(_v6(rows).nodes) == 3
    unverified = deepcopy(rows)
    del unverified["observations"][0]["source_payload"]
    assert len(_v6(unverified).nodes) == 3
    null = deepcopy(rows)
    null["observations"][0][projected] = None
    null["observations"][0]["source_payload"][native] = None
    nodes = _v6(null).nodes
    assert (
        next(
            node for node in nodes if node.node_level == "source_taxon"
        ).source_taxon_id
        == 1
    )


def test_v6_also_enforces_v5_specimen_policy() -> None:
    rows = _source()
    rows["observations"][0]["source_payload"]["elementtype"] = "charcoal"
    assert (
        _v6(rows).admission_refusals[0].reason_code == "inconsistent_source_projection"
    )


def test_v6_requires_its_matching_policy_identity_and_stays_in_memory(
    tmp_path: Path,
) -> None:
    result = _v6(_source())
    assert result.context.config_digest != constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST
    assert (
        constants.source_node_config_payload(
            producer_version=result.context.producer_version
        )["schema_version"]
        == "neotoma-source-chronology-config.v6"
    )
    with pytest.raises(ValueError):
        SourceNodeContext(
            config_digest=constants.SPECIMEN_SOURCE_NODE_CONFIG_DIGEST,
            producer_version=constants.IDENTITY_NODE_PRODUCER_VERSION,
            source_snapshot_id=SNAPSHOT,
            build_id=BUILD,
        )
    with pytest.raises(ValueError):
        SourceNodeContext(
            config_digest=constants.IDENTITY_SOURCE_NODE_CONFIG_DIGEST,
            source_snapshot_id=SNAPSHOT,
            build_id=BUILD,
        )
    with pytest.raises(ValueError, match="in-memory-only"):
        materialize_source_chronology_nodes(
            result, output_root=tmp_path / "v6", allowed_output_parent=tmp_path
        )
    assert not (tmp_path / "v6").exists()
    with pytest.raises(ValueError, match="in-memory-only"):
        build_source_chronology_atlas_projection(
            result, detail_record_ids={"neotoma:site:site-SE"}
        )
    legacy = derive(_source())
    atlas = build_source_chronology_atlas_projection(
        legacy, detail_record_ids={"neotoma:site:site-SE"}
    )
    with pytest.raises(ValueError, match="in-memory-only"):
        validate_source_chronology_atlas_projection(
            result, atlas, detail_record_ids={"neotoma:site:site-SE"}
        )


def test_rehashed_materialization_with_foreign_native_taxon_is_refused(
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
    observation["source_payload"]["taxonid"] = 999999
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
    result = _v6(data)
    assert not result.nodes
    assert any(
        item.reason_code == "inconsistent_source_projection"
        for item in result.admission_refusals
    )
