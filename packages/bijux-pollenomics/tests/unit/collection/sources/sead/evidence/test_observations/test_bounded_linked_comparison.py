"""Bounded comparison rederives all chronology-dependent linked surfaces."""

from dataclasses import replace
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    materialize_sead_full_evidence_admission,
)
from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    service as admission_service,
)
from bijux_pollenomics.collection.sources.sead.evidence.bundle import derivation
from bijux_pollenomics.reporting.map_document.evidence_projection.sead.admission import (
    validate_evidence_headers,
)

from .support import _acquire, _full_admission_inputs, _FullEvidencePostgrestFixture


class _QualifiedFixture(_FullEvidencePostgrestFixture):
    def __init__(self, qualifier: str | None, second_date: bool) -> None:
        super().__init__()
        self.qualifier = qualifier
        self.second_date = second_date

    def __call__(self, endpoint: str, **kwargs: object) -> object:
        result = super().__call__(endpoint, **kwargs)  # type: ignore[arg-type]
        if not isinstance(result, list):
            return result
        for row in result:
            if endpoint.endswith("/tbl_age_types") and "age_type" in row:
                row["age_type"] = "AD"
            if endpoint.endswith("/tbl_analysis_dating_ranges"):
                row.update(
                    low_value=1558, high_value=None, low_qualifier=self.qualifier
                )
        if (
            endpoint.endswith("/tbl_analysis_dating_ranges")
            and result
            and self.second_date
        ):
            result.append(
                {**result[0], "analysis_dating_range_id": 2, "low_qualifier": None}
            )
        return result


@pytest.mark.parametrize(
    ("qualifier", "second_date"), [("from", False), (None, False), ("from", True)]
)
def test_comparison_rederives_claim_entity_observation_and_refusal(
    tmp_path: Path,
    qualifier: str | None,
    second_date: bool,
) -> None:
    capture = _acquire(tmp_path / "capture", _QualifiedFixture(qualifier, second_date))
    snapshot = capture.manifest_path.parent.resolve()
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
        root = admitted.output_root
        before = cast(
            dict[str, Any],
            derivation.build_sead_source_native_evidence_bundle(
                root, expected_identity=expected
            ),
        )
        bounded = cast(
            dict[str, Any],
            derivation.build_bounded_linked_comparison(
                root, expected_identity=expected
            ),
        )
        after = cast(
            dict[str, Any],
            derivation.build_sead_source_native_evidence_bundle(
                root, expected_identity=expected
            ),
        )
        with pytest.raises(ValueError):
            derivation.build_bounded_linked_comparison(
                root, expected_identity=replace(expected, run_id="wrong-run")
            )
    assert before == after
    old_claims = before["chronology_claims.json"]["claims"]
    new_claims = bounded["chronology_claims.json"]["claims"]
    old = next(row for row in old_claims if row["claim_type"] == "dating_range")
    new = next(row for row in new_claims if row["claim_type"] == "dating_range")
    assert old["chronology_eligibility"] == "eligible"
    assert new["chronology_eligibility"] == ("refused" if qualifier else "eligible")
    assert ("qualified_one_sided_interval" in new["reason_codes"]) == bool(qualifier)
    assert new["chronology_claim_id"] == old["chronology_claim_id"]
    old_relation = before["observation_relation_index.json"]["entity_relations"][0][
        "chronology_link"
    ]
    new_relation = bounded["observation_relation_index.json"]["entity_relations"][0][
        "chronology_link"
    ]
    assert old["chronology_claim_id"] in old_relation["eligible_claim_ids"]
    assert (new["chronology_claim_id"] in new_relation["eligible_claim_ids"]) != bool(
        qualifier
    )
    eligible_count = int(not qualifier) + int(second_date)
    for observation in bounded["source_native_observations.json"]["observations"]:
        assert observation["chronology_link"]["status"] == (
            "direct_analysis_entity_eligible_claim"
            if eligible_count
            else "direct_analysis_entity_context_only"
        )
        assert observation["chronology_link"]["eligible_claim_count"] == eligible_count
        assert (
            "eligible_chronology_claim_unavailable_at_analysis_entity"
            in observation["event_refusal_reason_codes"]
        ) == (eligible_count == 0)
    observations = bounded["source_native_observations.json"]["observations"]
    events = bounded["evidence_events.json"]
    assert events["observation_denominator"] == len(observations)
    assert events["refused_event_count"] == len(observations)
    assert {row["observation_id"] for row in events["refusals"]} == {
        row["observation_id"] for row in observations
    }
    refusals = {row["observation_id"]: row for row in events["refusals"]}
    for observation in observations:
        refusal = refusals[observation["observation_id"]]
        assert refusal["reason_codes"] == observation["event_refusal_reason_codes"]
        assert (
            refusal["eligible_chronology_claim_count"]
            == observation["chronology_link"]["eligible_claim_count"]
        )
    for document in (
        bounded["chronology_claims.json"],
        bounded["observation_relation_index.json"],
        bounded["source_native_observations.json"],
        events,
    ):
        assert document["interpretation_status"] == "unaccepted_comparison"
        assert (
            document["producer_code_identity"] == "external_execution_receipt_required"
        )
        assert document["country_authority_id"] == expected.country_authority_id
        assert (
            document["country_authority_artifact_digest"]
            == expected.country_authority_artifact_digest
        )
    with pytest.raises(ValueError, match="schema is unsupported"):
        validate_evidence_headers(
            bounded["chronology_claims.json"],
            bounded["source_native_observations.json"],
            bounded["observation_relation_index.json"],
            events,
        )
    assert bounded["source_native_observations.json"]["schema_version"].endswith(".v2")
    assert (
        bounded["source_native_observations.json"]["interpretation_status"]
        == "unaccepted_comparison"
    )
