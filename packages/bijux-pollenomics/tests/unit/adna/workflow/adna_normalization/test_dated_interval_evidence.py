"""Undated methods cannot change the class of a numeric locality interval."""

from collections.abc import Iterator
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch
from bijux_pollenomics.adna.projects.evidence.chronology.models import (
    AdnaProjectSampleChronologyRow,
)
from bijux_pollenomics.adna.projects.registry.samples import AdnaCuratedSampleRow
from bijux_pollenomics.adna.workflow.normalization.chronology import (
    _aggregate_locality_chronology,
)


@pytest.fixture
def source_bound_epoch() -> Iterator[None]:
    with source_bound_chronology_epoch():
        yield


@pytest.mark.usefixtures("source_bound_epoch")
def test_undated_direct_method_does_not_reclassify_contextual_interval() -> None:
    samples = cast(
        tuple[AdnaCuratedSampleRow, ...],
        (
            SimpleNamespace(stable_sample_id="dated"),
            SimpleNamespace(stable_sample_id="undated"),
        ),
    )
    dated = SimpleNamespace(
        chronology_text="archaeological 100-200 BP",
        time_start_bp=100,
        time_end_bp=200,
        chronology_evidence_class="archaeological_context_date",
        chronology_precision_posture="contextual_interval",
    )
    undated = SimpleNamespace(
        chronology_text="direct method, date unavailable",
        time_start_bp=None,
        time_end_bp=None,
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_precision_posture="sample_precise_point",
    )
    lookup = cast(
        dict[str, AdnaProjectSampleChronologyRow], {"dated": dated, "undated": undated}
    )
    result = _aggregate_locality_chronology(
        sample_rows=samples,
        chronology_lookup=lookup,
        fallback_text="",
        fallback_start_bp=None,
        fallback_end_bp=None,
        dating_basis="mixed_radiocarbon_and_archaeological_context",
    )
    assert (result.time_start_bp, result.time_end_bp) == (100, 200)
    assert result.evidence_class == "archaeological_context_date"
    assert result.precision_posture == "contextual_interval"


@pytest.mark.usefixtures("source_bound_epoch")
def test_numeric_interval_with_unknown_method_stays_unresolved() -> None:
    sample = cast(
        tuple[AdnaCuratedSampleRow, ...], (SimpleNamespace(stable_sample_id="one"),)
    )
    row = SimpleNamespace(
        chronology_text="100-200 BP",
        time_start_bp=100,
        time_end_bp=200,
        chronology_evidence_class="unresolved",
        chronology_precision_posture="unresolved",
    )
    result = _aggregate_locality_chronology(
        sample_rows=sample,
        chronology_lookup=cast(dict[str, AdnaProjectSampleChronologyRow], {"one": row}),
        fallback_text="",
        fallback_start_bp=None,
        fallback_end_bp=None,
        dating_basis="mixed_radiocarbon_and_archaeological_context",
    )
    assert (result.time_start_bp, result.time_end_bp) == (100, 200)
    assert result.evidence_class == "unresolved"
    assert result.precision_posture == "unresolved"


@pytest.mark.usefixtures("source_bound_epoch")
def test_mixed_dated_methods_do_not_label_the_hull_as_direct() -> None:
    samples = cast(
        tuple[AdnaCuratedSampleRow, ...],
        (
            SimpleNamespace(stable_sample_id="direct"),
            SimpleNamespace(stable_sample_id="context"),
        ),
    )
    lookup = cast(
        dict[str, AdnaProjectSampleChronologyRow],
        {
            "direct": SimpleNamespace(
                chronology_text="100 BP",
                time_start_bp=100,
                time_end_bp=100,
                chronology_evidence_class="direct_radiocarbon_date",
                chronology_precision_posture="sample_precise_point",
            ),
            "context": SimpleNamespace(
                chronology_text="200 BP",
                time_start_bp=200,
                time_end_bp=200,
                chronology_evidence_class="archaeological_context_date",
                chronology_precision_posture="contextual_interval",
            ),
        },
    )
    result = _aggregate_locality_chronology(
        sample_rows=samples,
        chronology_lookup=lookup,
        fallback_text="",
        fallback_start_bp=None,
        fallback_end_bp=None,
        dating_basis="mixed_radiocarbon_and_archaeological_context",
    )
    assert (result.time_start_bp, result.time_end_bp) == (100, 200)
    assert result.evidence_class == "unresolved"
    assert result.precision_posture == "unresolved"
