"""Source-limit chronology must reach every linked refusal surface."""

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


class _SourceLimitFixture(_FullEvidencePostgrestFixture):
    def __call__(self, endpoint: str, **kwargs: object) -> object:
        result = super().__call__(endpoint, **kwargs)  # type: ignore[arg-type]
        if isinstance(result, list):
            for row in result:
                if endpoint.endswith("/tbl_age_types"):
                    row["age_type"] = "cal BP"
                if endpoint.endswith("/tbl_dating_uncertainty"):
                    row.update(
                        uncertainty="From",
                        description="Oldest possible age; may be open ended",
                    )
                if endpoint.endswith("/tbl_analysis_dating_ranges"):
                    row.update(
                        low_value=1000,
                        high_value=None,
                        low_qualifier=None,
                        high_qualifier=None,
                        dating_uncertainty_id=1,
                    )
        return result


def test_source_limit_reaches_linked_relations_and_observations(tmp_path: Path) -> None:
    capture = _acquire(tmp_path / "capture", _SourceLimitFixture())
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
        previous = cast(
            dict[str, Any],
            derivation.build_bounded_linked_comparison(
                root, expected_identity=expected
            ),
        )
        revised = cast(
            dict[str, Any],
            derivation.build_source_limit_linked_comparison(
                root, expected_identity=expected
            ),
        )
        assert previous == derivation.build_bounded_linked_comparison(
            root, expected_identity=expected
        )
    old = next(
        x
        for x in previous["chronology_claims.json"]["claims"]
        if x["claim_type"] == "dating_range"
    )
    new = next(
        x
        for x in revised["chronology_claims.json"]["claims"]
        if x["claim_type"] == "dating_range"
    )
    assert old["chronology_eligibility"] == "eligible"
    assert new["chronology_eligibility"] == "refused"
    relation = revised["observation_relation_index.json"]["entity_relations"][0][
        "chronology_link"
    ]
    assert new["chronology_claim_id"] not in relation["eligible_claim_ids"]
    for item in revised["source_native_observations.json"]["observations"]:
        assert item["chronology_link"]["eligible_claim_count"] == len(
            relation["eligible_claim_ids"]
        )
    with pytest.raises(ValueError):
        validate_evidence_headers(
            revised["chronology_claims.json"],
            revised["observation_relation_index.json"],
            revised["source_native_observations.json"],
            revised["evidence_events.json"],
        )
