"""Check source-bound precision for explicit approximate point dates."""

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch
from bijux_pollenomics.adna.domain.models import AdnaChronology
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _precision_posture_for,
)
from bijux_pollenomics.adna.workflow.normalization.chronology import (
    _fallback_chronology_precision_posture,
    normalize_chronology_text,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1100 ± 5 BP", "sample_approximate_or_modeled"),
        ("1100 +/- 5 BP", "sample_approximate_or_modeled"),
        ("about 50 BP", "sample_approximate_or_modeled"),
        ("ca 50 BP", "sample_approximate_or_modeled"),
        ("ca. 50 BP", "sample_approximate_or_modeled"),
        ("approximately 50 BP", "sample_approximate_or_modeled"),
        ("50 BP", "sample_precise_point"),
        ("1100 ± 0 BP", "sample_precise_point"),
    ],
)
def test_source_bound_point_precision_tracks_reported_uncertainty(
    text: str, expected: str
) -> None:
    with source_bound_chronology_epoch():
        chronology = normalize_chronology_text(text)
        assert _fallback_chronology_precision_posture(chronology) == expected
        assert (
            _precision_posture_for(
                chronology_text=text,
                chronology=chronology,
                chronology_strength="sample_owned_interval",
                chronology_evidence_class="direct_radiocarbon_date",
                chronology_normalization_status="normalized_point",
            )
            == expected
        )


def test_context_and_unresolved_evidence_keep_their_existing_postures() -> None:
    with source_bound_chronology_epoch():
        chronology = normalize_chronology_text("about 50 BP")
        for strength, evidence, expected in (
            (
                "project_context_interval",
                "archaeological_context_date",
                "contextual_interval",
            ),
            ("sample_owned_interval", "unresolved", "unresolved"),
        ):
            assert (
                _precision_posture_for(
                    chronology_text=chronology.original_text,
                    chronology=chronology,
                    chronology_strength=strength,
                    chronology_evidence_class=evidence,
                    chronology_normalization_status="normalized_point",
                )
                == expected
            )


def test_legacy_precision_and_empty_or_invalid_uncertainty() -> None:
    chronology = normalize_chronology_text("1100 ± 5 BP")
    assert _fallback_chronology_precision_posture(chronology) == "sample_precise_point"
    with source_bound_chronology_epoch():
        for stddev, expected in (
            ("", "sample_precise_point"),
            ("0", "sample_precise_point"),
            ("5", "sample_approximate_or_modeled"),
            ("unknown", "sample_approximate_or_modeled"),
        ):
            chronology = AdnaChronology(
                original_text="50 BP",
                time_start_bp=50,
                time_end_bp=50,
                time_mean_bp=50,
                date_stddev_bp=stddev,
            )
            assert _fallback_chronology_precision_posture(chronology) == expected


def test_source_row_cannot_override_its_own_explicit_uncertainty() -> None:
    from dataclasses import replace

    from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
        _resolve_chronology_source,
    )
    from tests.unit.adna.projects.evidence.chronology.test_elapsed_age_evidence import (
        _master,
    )

    with source_bound_chronology_epoch():
        for text, expected in (
            ("1100 ± 5 BP", "sample_approximate_or_modeled"),
            ("about 50 BP", "sample_approximate_or_modeled"),
            ("50 BP", "sample_precise_point"),
        ):
            row = replace(
                _master(text),
                chronology_evidence_class="direct_radiocarbon_date",
                chronology_precision_posture="sample_precise_point",
            )
            resolved = _resolve_chronology_source(
                master_row=row,
                site_row=None,
                dating_basis="mixed_radiocarbon_and_archaeological_context",
            )
            assert resolved.chronology_precision_posture == expected
