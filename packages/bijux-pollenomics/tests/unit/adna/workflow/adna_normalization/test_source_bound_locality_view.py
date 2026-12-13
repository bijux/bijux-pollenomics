"""Source-bound locality and sample views share one chronology policy."""

from dataclasses import replace
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import (
    source_bound_chronology,
    source_bound_chronology_epoch,
)
from bijux_pollenomics.adna.workflow.normalization import localities
from bijux_pollenomics.adna.workflow.normalization.models import AdnaProjectSummary
from bijux_pollenomics.adna.workflow.normalization.source_bound import (
    build_source_bound_locality_view,
)

from .test_project_locality_chronology import _construct, _samples


def test_actual_locality_consumer_keeps_sample_policy_and_restores_legacy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    legacy_samples = _samples()
    legacy_locality = _construct(monkeypatch, legacy_samples)
    original = [sample.as_dict() for sample in legacy_samples]
    young = legacy_samples[0]
    unresolved = replace(
        young.chronology,
        original_text="Tip Age (years ago): 5500",
        time_start_bp=None,
        time_end_bp=None,
        time_mean_bp=None,
        evidence_class="unresolved",
        precision_posture="unresolved",
        refusal_reason_code="source_age_epoch_or_scale_unresolved",
    )
    current_samples = (
        replace(
            young,
            chronology=unresolved,
            chronology_strength="unresolved",
            chronology_normalization_status="unresolved",
        ),
        *legacy_samples[1:],
    )
    project = getattr(localities, "build_species_archive_projects")("Ovis aries")[0]
    observed: list[tuple[str, bool]] = []

    def sample_records(*_args: object) -> tuple[Any, tuple[()]]:
        observed.append(("samples", source_bound_chronology()))
        return current_samples, ()

    def chronology_rows(*_args: object) -> tuple[SimpleNamespace, ...]:
        observed.append(("chronology", source_bound_chronology()))
        return tuple(
            SimpleNamespace(
                repo_stable_sample_id=sample.master_id,
                chronology_text=sample.time_label,
                time_start_bp=sample.time_start_bp,
                time_end_bp=sample.time_end_bp,
                chronology_evidence_class=sample.chronology.evidence_class,
                chronology_precision_posture=sample.chronology.precision_posture,
            )
            for sample in current_samples
        )

    monkeypatch.setattr(
        "bijux_pollenomics.adna.workflow.normalization.source_bound._build_sample_records",
        sample_records,
    )
    monkeypatch.setattr(
        localities, "build_project_sample_chronology_rows", chronology_rows
    )
    view = build_source_bound_locality_view(
        "Ovis aries", (cast(AdnaProjectSummary, project),)
    )
    assert observed == [("samples", True), ("chronology", True)]
    assert not source_bound_chronology()
    assert view["schema_version"] == "animal-source-bound-locality-view.v1"
    assert (
        view["source_authentication"] == view["source_completeness"] == "not_verified"
    )
    assert view["publication_status"] == "not_published"
    assert view["sample_refusals"] == view["locality_refusals"] == []
    [row] = cast(list[dict[str, Any]], view["localities"])
    assert row["sample_ids"] == ["young", "old", "missing"]
    assert row["chronology"]["time_start_bp"] == 300
    assert row["chronology"]["time_end_bp"] == 310
    [young_support, old_support, missing_support] = row["sample_chronologies"]
    assert young_support["chronology"]["time_start_bp"] is None
    assert young_support["chronology"]["original_text"] == "Tip Age (years ago): 5500"
    assert (
        young_support["chronology"]["refusal_reason_code"]
        == "source_age_epoch_or_scale_unresolved"
    )
    assert old_support["chronology"]["time_start_bp"] == 300
    assert missing_support["chronology"]["time_start_bp"] is None
    assert legacy_locality.time_start_bp == 100
    assert [sample.as_dict() for sample in legacy_samples] == original


def test_view_restores_outer_policy_after_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args: object) -> None:
        assert source_bound_chronology()
        raise ValueError("source unavailable")

    monkeypatch.setattr(
        "bijux_pollenomics.adna.workflow.normalization.source_bound._build_sample_records",
        fail,
    )
    with pytest.raises(ValueError, match="source unavailable"):
        build_source_bound_locality_view("Ovis aries", ())
    assert not source_bound_chronology()
    with source_bound_chronology_epoch():
        with pytest.raises(ValueError, match="source unavailable"):
            build_source_bound_locality_view("Ovis aries", ())
        assert source_bound_chronology()
    assert not source_bound_chronology()


def test_view_retains_sample_and_locality_refusals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sample_refusal = SimpleNamespace(as_dict=lambda: {"reason": "sample_missing"})
    locality_refusal = SimpleNamespace(as_dict=lambda: {"reason": "locality_missing"})

    def samples(*_args: object) -> tuple[tuple[()], tuple[SimpleNamespace, ...]]:
        assert source_bound_chronology()
        return (), (sample_refusal,)

    def records(
        *_args: object, **kwargs: object
    ) -> tuple[tuple[()], tuple[SimpleNamespace, ...]]:
        assert source_bound_chronology()
        assert kwargs["sample_records"] == ()
        return (), (locality_refusal,)

    monkeypatch.setattr(
        "bijux_pollenomics.adna.workflow.normalization.source_bound._build_sample_records",
        samples,
    )
    monkeypatch.setattr(
        "bijux_pollenomics.adna.workflow.normalization.source_bound.build_species_project_locality_records",
        records,
    )
    view = build_source_bound_locality_view("Ovis aries", ())
    assert view["sample_refusals"] == [{"reason": "sample_missing"}]
    assert view["locality_refusals"] == [{"reason": "locality_missing"}]
    assert not source_bound_chronology()
