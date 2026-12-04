from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis.propagation.source_chronology import (
    SOURCE_NODE_CONFIG_DIGEST,
    SourceNodeContext,
    derive_neotoma_source_chronology_nodes,
    source_node_config_payload,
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
from tests.support.neotoma import country_decisions, download_row

from .support import derive, source_rows


@pytest.mark.parametrize(
    "payload",
    [
        {"value": 0, "units": "NISP"},
        {"value": 3, "units": "grains/ml"},
        {"value": 3.0, "units": "NISP"},
        {"units": "NISP"},
        {"value": 3},
    ],
)
def test_present_native_payload_contradiction_is_counted_refusal(
    payload: dict[str, object],
) -> None:
    rows = source_rows()
    rows["observations"][0]["source_payload"] = payload
    result = derive(rows)
    assert not result.nodes
    assert result.reconciliation.eligible_observation_count == 0
    assert [refusal.reason_code for refusal in result.admission_refusals] == [
        "inconsistent_source_projection"
    ]


def test_legacy_missing_payload_remains_unverified_and_consistent_payload_passes() -> (
    None
):
    rows = source_rows()
    assert len(derive(rows).nodes) == 3
    rows["observations"][0]["source_payload"] = {"value": 3, "units": "NISP"}
    assert len(derive(rows).nodes) == 3
    policy = source_node_config_payload()
    assert (
        policy["native_payload_review"]
        == "present-exact-value-unit-status;missing-unverified"
    )
    assert policy["schema_version"] == "neotoma-source-chronology-config.v4"
    assert (
        policy["native_payload_authority"]
        == "internal-consistency-only-not-source-authentication"
    )


def test_inconsistent_native_status_and_malformed_payload_refuse() -> None:
    for payload, status in (
        ({"value": 3, "units": "NISP"}, "source_null"),
        ([3], "reported_value"),
        (None, "reported_value"),
    ):
        rows = source_rows()
        rows["observations"][0]["source_payload"] = payload
        rows["observations"][0]["detection_status"] = status
        result = derive(rows)
        assert not result.nodes
        assert (
            result.admission_refusals[0].reason_code == "inconsistent_source_projection"
        )


@pytest.mark.parametrize(
    ("payload", "value", "unit", "status", "reason"),
    [
        (
            {"units": "NISP"},
            None,
            "NISP",
            "not_provided_by_source",
            "non_positive_observation",
        ),
        (
            {"value": None, "units": "NISP"},
            None,
            "NISP",
            "source_null",
            "non_positive_observation",
        ),
        (
            {"value": 0, "units": "NISP"},
            0,
            "NISP",
            "reported_value",
            "non_positive_observation",
        ),
        (
            {"value": True, "units": "NISP"},
            True,
            "NISP",
            "reported_value",
            "non_positive_observation",
        ),
        (
            {"value": 3, "units": ""},
            3,
            "",
            "reported_value",
            "measurement_semantics_missing",
        ),
        ({"value": 3}, 3, None, "reported_value", "measurement_semantics_missing"),
    ],
)
def test_consistent_payload_retains_observation_refusal(
    payload: dict[str, object], value: object, unit: object, status: str, reason: str
) -> None:
    rows = source_rows()
    observation = rows["observations"][0]
    observation.update(
        source_payload=payload,
        source_value=value,
        source_unit=unit,
        detection_status=status,
    )
    result = derive(rows)
    assert not result.nodes
    assert [refusal.reason_code for refusal in result.admission_refusals] == [reason]


@pytest.mark.parametrize("native_payload", [{"value": 0, "units": "NISP"}, None])
def test_coherently_rehashed_materialization_cannot_promote_contradictory_presence(
    tmp_path: Path,
    native_payload: dict[str, object] | None,
) -> None:
    source = download_row()
    snapshot_id = "sha256:" + "a" * 64
    build_id = "sha256:" + "b" * 64
    snapshot = build_neotoma_relational_snapshot(
        [source],
        source_snapshot_id=snapshot_id,
        build_id=build_id,
        country_by_site_id=country_decisions([source]),
    )
    observation = next(
        row
        for row in cast(list[dict[str, Any]], snapshot["observations"])
        if row["source_element_type"] == "pollen"
    )
    observation["source_payload"] = native_payload
    observation["source_value"] = 9
    path = materialize_neotoma_relational_snapshot(tmp_path / "relational", snapshot)
    manifest = validate_neotoma_relational_materialization(path.parent)

    def rows(surface: str) -> list[dict[str, object]]:
        return [
            row
            for part in cast(dict[str, Any], manifest["surfaces"])[surface]["parts"]
            for row in json.loads((path.parent / part["path"]).read_bytes())["rows"]
        ]

    result = derive_neotoma_source_chronology_nodes(
        observations=rows("observations"),
        samples=rows("samples"),
        sites=rows("sites"),
        variables=rows("variables"),
        chronologies=rows("age_claims"),
        context=SourceNodeContext(
            config_digest=SOURCE_NODE_CONFIG_DIGEST,
            source_snapshot_id=snapshot_id,
            build_id=build_id,
        ),
    )
    assert not result.nodes
    assert result.reconciliation.eligible_observation_count == 0
    assert "inconsistent_source_projection" in {
        refusal.reason_code for refusal in result.admission_refusals
    }
    assert result.reconciliation.propagation_eligible_event_count == 0
