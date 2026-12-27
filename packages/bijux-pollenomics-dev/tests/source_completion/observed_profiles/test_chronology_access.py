"""Joint profile inputs cannot reuse counts under a different decision context."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
    chronology_access as module,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    LABORATORY_EVIDENCE,
    OBSERVED_PROFILES,
    TEMPORAL_POOLING,
)


@pytest.mark.parametrize(
    "purpose", [OBSERVED_PROFILES, LABORATORY_EVIDENCE, TEMPORAL_POOLING]
)
def test_both_source_classes_observe_one_frozen_decision_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, purpose: str
) -> None:
    request = UseRequest(
        SourceIdentity("neotoma:dataset:1", "a" * 64, "b" * 64),
        "counts",
        "analysis",
        purpose,
    )
    denial = DecisionRecord(
        "deny-counts",
        request,
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "evidence",
    )
    records = [denial]
    context = {"attribution": "required"}
    events = []

    def counts(*args: Any, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["purpose"] == purpose
        assert kwargs["reviewer_records"] == (denial,)
        assert kwargs["reviewer_context"] == {"attribution": "required"}
        records.clear()
        context["attribution"] = "external mutation"
        events.append("fresh_count_assessment")
        return {
            "source_use": {
                "permitted": {},
                "blocked": {"neotoma:dataset:1": "review_decision_refused"},
            }
        }

    def ages(current: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["purpose"] == purpose
        assert not current["source_use"]["permitted"]
        assert kwargs["reviewer_records"] == (denial,)
        assert kwargs["reviewer_context"] == {"attribution": "required"}
        events.append("same_context_age_assessment")
        return {"ages": {}, "refusals": {"neotoma:dataset:1": "count_use_refused"}}

    monkeypatch.setattr(module, "collect", counts)
    monkeypatch.setattr(module, "_capture_source_ages", ages)
    counted, dated = module.collect_profile_inputs(
        tmp_path,
        tmp_path,
        tmp_path,
        "a" * 64,
        tmp_path,
        policy=tmp_path,
        capture_receipt=tmp_path,
        trusted_capture_sha256="b" * 64,
        public_responses=tmp_path,
        purpose=purpose,
        reviewer_records=records,
        reviewer_context=context,
    )
    assert events == ["fresh_count_assessment", "same_context_age_assessment"]
    assert not counted["source_use"]["permitted"] and not dated["ages"]


def test_joined_chronology_refuses_wrong_or_unreviewed_purpose(tmp_path: Path) -> None:
    common: dict[str, Any] = {
        "policy": tmp_path,
        "capture_receipt": tmp_path,
        "trusted_capture_sha256": "a" * 64,
        "public_responses": tmp_path,
        "historical_records": None,
    }
    with pytest.raises(ValueError, match="different source-use purpose"):
        module._capture_source_ages(
            {"source_use": {"purpose": "swedish-cereal-laboratory-review"}},
            tmp_path,
            tmp_path,
            **common,
        )
    with pytest.raises(ValueError, match="Unsupported joined chronology purpose"):
        module._capture_source_ages(
            {"source_use": {"purpose": "other"}},
            tmp_path,
            tmp_path,
            purpose="other",
            **common,
        )
