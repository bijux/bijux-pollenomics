"""Preserve source method and date context without inferring pollen events."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    materialize_sead_full_evidence_admission,
)
from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    service as admission_service,
)
from bijux_pollenomics.collection.sources.sead.evidence.bundle import (
    build_sead_source_native_evidence_bundle,
)

from .support import _acquire, _full_admission_inputs, _FullEvidencePostgrestFixture


class CeramicContext(_FullEvidencePostgrestFixture):
    """Synthetic non-pollen values sharing a pollen-described date method."""

    def __init__(self, older: int | None, younger: int | None) -> None:
        super().__init__(broad_labels=True)
        self.older = older
        self.younger = younger

    def __call__(self, endpoint: str, **kwargs: Any) -> object:
        payload = super().__call__(endpoint, **kwargs)
        assert isinstance(payload, list)
        table = endpoint.rsplit("/", 1)[-1]
        for row in payload:
            if "method_id" in row:
                row["method_id"] = 128
            if table == "tbl_methods":
                row.update(
                    method_name="Archaeological period calendar years",
                    method_abbrev_or_alt_name="ArchPerCal",
                    description="Synthetic shared pollen-zone description",
                )
            if table == "tbl_value_classes":
                row["name"] = "Ceramic sherd"
            if table == "tbl_abundances":
                row["abundance"] = 1
            if table == "tbl_relative_dates":
                row["notes"] = "Synthetic source period"
            if table == "tbl_relative_ages":
                row.update(
                    relative_age_name="Synthetic period",
                    cal_age_older=self.older,
                    cal_age_younger=self.younger,
                )
        return payload


@pytest.mark.parametrize(
    "older,younger,status,interval",
    [
        (1050, 780, "calendar", (780, 1050)),
        (780, 1050, "calendar_order_conflict", (None, None)),
        (None, 1050, "calendar_partial", (None, None)),
    ],
)
def test_shared_method_does_not_promote_ceramic_values(
    tmp_path: Path,
    older: int | None,
    younger: int | None,
    status: str,
    interval: tuple[int | None, int | None],
) -> None:
    """Exercise acquisition, admitted evidence and refusal with source-owned fields."""
    result = _acquire(tmp_path / "capture", CeramicContext(older, younger))
    snapshot = result.manifest_path.parent.resolve()
    decisions, parent, expected = _full_admission_inputs(snapshot, tmp_path)
    with (
        patch.object(
            admission_service,
            "_load_validated_boundary_authority",
            return_value=object(),
        ),
        patch.object(
            admission_service,
            "_validate_country_accounting",
            return_value={"reconciles": True},
        ),
    ):
        admitted = materialize_sead_full_evidence_admission(
            snapshot,
            country_decisions_path=decisions,
            parent_admission_path=parent,
            output_root=(tmp_path / "admitted").resolve(),
            expected_identity=expected,
        )
        bundle = build_sead_source_native_evidence_bundle(
            admitted.output_root, expected_identity=expected
        )
    events = bundle["evidence_events.json"]
    assert events["eligible_event_count"] == 0
    assert events["refused_event_count"] == 4
    assert events["events"] == []
    observations = bundle["source_native_observations.json"]["observations"]
    assert isinstance(observations, list)
    value = next(
        row for row in observations if row["source_table"] == "tbl_analysis_values"
    )
    assert value["event_eligibility"] == "refused"
    assert "source_classification_not_accepted" in value["event_refusal_reason_codes"]
    assert value["source_value"] == "0"
    # This source-native owner currently refuses every event pending a governed
    # source classification. A positive taxon-linked count is not an admitted
    # pollen classification and exercises that boundary separately.
    linked_count = next(
        row for row in observations if row["source_table"] == "tbl_abundances"
    )
    assert linked_count["source_value"] == 1
    assert linked_count["taxon_status"] == "source_native_linked"
    assert linked_count["event_eligibility"] == "refused"
    assert (
        "source_classification_not_accepted"
        in linked_count["event_refusal_reason_codes"]
    )
    # Neotoma's distinct source-native predicate has a positive classification
    # case; it is not an admission decision for these SEAD observations.
    from bijux_pollenomics.collection.sources.neotoma.relational.variables import (
        is_native_pollen,
    )

    assert is_native_pollen("pollen", "pollen")
    assert not is_native_pollen("ceramic", "pollen")
    relations = bundle["observation_relation_index.json"]
    semantics = relations["value_semantics"]
    assert isinstance(semantics, list)
    assert semantics[0]["value_class"]["name"] == "Ceramic sherd"
    assert semantics[0]["value_class"]["method_id"] == 128
    assert (
        value["source_semantics"]["value_semantics_id"]
        == semantics[0]["value_semantics_id"]
    )
    methods = json.loads(
        (admitted.output_root / "payloads/tbl_methods.json").read_bytes()
    )["rows"]
    assert methods[0]["method_id"] == 128
    assert methods[0]["description"] == "Synthetic shared pollen-zone description"
    claims = bundle["chronology_claims.json"]["claims"]
    assert isinstance(claims, list)
    relative = next(row for row in claims if row["claim_type"] == "relative_period")
    assert relative["source_site_id"] == "1"
    assert relative["latitude_dd"] == 56.0
    assert relative["longitude_dd"] == 13.0
    assert relative["sample_group_id"] == 1
    assert relative["physical_sample_id"] == 1
    assert relative["analysis_entity_id"] == 1
    assert relative["dataset_id"] == 1
    lineage = relative["source_relation_path"]
    assert [step["table"] for step in lineage] == [
        "tbl_sites",
        "tbl_sample_groups",
        "tbl_physical_samples",
        "tbl_analysis_entities",
        "tbl_datasets",
        "tbl_relative_dates",
    ]
    assert [step["value"] for step in lineage] == ["1", 1, 1, 1, 1, "1"]
    assert relative["site_uuid"] == "00000000-0000-4000-8000-000000000001"
    assert (
        relative["country_code"] == "SE"
    )  # The fixture supplies a synthetic boundary decision.
    assert relative["chronology_eligibility"] == "refused"
    assert relative["comparability_status"] == "context_only"
    source = relative["source_age_value"]
    assert source["method_id"] == 128
    assert source["relative_age_id"] == 1
    assert source["analysis_entity_id"] == 1
    assert source["source_age_bounds"]["cal_age_older"] == older
    assert source["source_age_bounds"]["cal_age_younger"] == younger
    assert source["source_age_bounds_status"] == status
    assert (source["time_start_bp"], source["time_end_bp"]) == interval
    assert source["notes"] == "Synthetic source period"
    assert "source_taxon_unavailable" in value["event_refusal_reason_codes"]
