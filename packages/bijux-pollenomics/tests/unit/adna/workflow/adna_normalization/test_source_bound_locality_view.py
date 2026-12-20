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

from .test_project_locality_chronology import _construct, _project, _samples


@pytest.fixture(autouse=True)
def _fixture_project_authority(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "bijux_pollenomics.adna.workflow.normalization.source_bound.validate_project_summaries",
        lambda *_, **__: None,
    )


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
    project = _project()
    observed: list[tuple[str, bool]] = []

    def sample_records(*_args: object, **_kwargs: object) -> tuple[Any, tuple[()]]:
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
    def fail(*_args: object, **_kwargs: object) -> None:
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

    def samples(
        *_args: object, **_kwargs: object
    ) -> tuple[tuple[()], tuple[SimpleNamespace, ...]]:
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
        "bijux_pollenomics.adna.workflow.normalization.source_bound._build_species_project_locality_records",
        records,
    )
    view = build_source_bound_locality_view("Ovis aries", ())
    assert view["sample_refusals"] == [{"reason": "sample_missing"}]
    assert view["locality_refusals"] == [{"reason": "locality_missing"}]
    assert not source_bound_chronology()


def test_real_sample_builder_and_locality_consumer_share_source_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import fields

    from bijux_pollenomics.adna.projects.registry.samples import AdnaCuratedSampleRow
    from bijux_pollenomics.adna.workflow.normalization import samples

    # The fixture configures the real locality producer's nonchronology inputs.
    _construct(monkeypatch, _samples())
    project = _project()
    source_rows = []
    for key in ("young", "old"):
        values: dict[str, Any] = {
            field.name: "" for field in fields(AdnaCuratedSampleRow)
        }
        values.update(
            species_latin_name="Ovis aries",
            species_common_name="sheep",
            stable_sample_id=key,
            project_accession="PRJEB41594",
            site_label="Test locality",
            political_entity="Sweden",
            sample_evidence_status="archive_native",
            sample_identity_resolution="final",
            source_family="test",
            source_release="source-release",
            record_modality="metadata_only",
            review_strength="source_bound",
            provenance_quality="source_bound",
            time_start_bp=None,
            time_end_bp=None,
            dating_basis="unknown",
            inclusion_status="included",
        )
        source_rows.append(AdnaCuratedSampleRow(**values))

    def curated(*_args: object, **_kwargs: object) -> tuple[AdnaCuratedSampleRow, ...]:
        return tuple(source_rows)

    def chronology(*_args: object) -> tuple[SimpleNamespace, ...]:
        scoped = source_bound_chronology()
        rows = []
        for key in ("young", "old"):
            elapsed = key == "young" and scoped
            age = 5500 if key == "young" else 300
            rows.append(
                SimpleNamespace(
                    repo_stable_sample_id=key,
                    chronology_text="Tip Age (years ago): 5500"
                    if elapsed
                    else f"{age} BP",
                    chronology_strength="unresolved"
                    if elapsed
                    else "sample_owned_interval",
                    chronology_evidence_class="unresolved"
                    if elapsed
                    else "archaeological_context_date",
                    chronology_precision_posture="unresolved"
                    if elapsed
                    else "sample_precise_point",
                    chronology_provenance_path="source/table",
                    chronology_provenance_kind="source_table",
                    chronology_provenance_locator=key,
                    chronology_provenance_text="controlled source row",
                    chronology_normalization_status="unresolved"
                    if elapsed
                    else "normalized_point",
                    chronology_conflict_note="",
                    time_start_bp=None if elapsed else age,
                    time_end_bp=None if elapsed else age,
                    time_mean_bp=None if elapsed else age,
                    dating_basis="unknown",
                )
            )
        return tuple(rows)

    for owner in (samples, localities):
        monkeypatch.setattr(owner, "build_species_curated_sample_rows", curated)
        monkeypatch.setattr(owner, "build_project_sample_chronology_rows", chronology)
    summaries = (cast(AdnaProjectSummary, project),)
    legacy_samples, _ = samples._build_sample_records("Ovis aries", summaries)
    legacy_young = next(row for row in legacy_samples if row.master_id == "young")
    assert legacy_young.time_start_bp == 5500
    view = build_source_bound_locality_view("Ovis aries", summaries)
    [row] = cast(list[dict[str, Any]], view["localities"])
    assert row["sample_count"] == 2
    assert row["chronology"]["time_start_bp"] == 300
    assert row["chronology"]["time_end_bp"] == 300
    owned = {entry["sample_id"]: entry for entry in row["sample_chronologies"]}
    assert owned["young"]["chronology"]["time_start_bp"] is None
    assert (
        owned["young"]["chronology"]["refusal_reason_code"]
        == "source_age_epoch_or_scale_unresolved"
    )
    assert owned["old"]["chronology"]["time_start_bp"] == 300
    assert legacy_young.time_start_bp == 5500
    assert not source_bound_chronology()
