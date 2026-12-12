"""AADR context is not direct specimen dating."""

from __future__ import annotations

from dataclasses import replace

import pytest

from bijux_pollenomics.adna.governance.atlas_candidates.chronology import (
    _atlas_public_chronology,
    _parse_chronology,
)
from bijux_pollenomics.adna.species.homo_sapiens.chronology import (
    merge_duplicate_samples,
)
from bijux_pollenomics.adna.species.homo_sapiens.records import (
    iter_homo_sapiens_samples_from_bytes,
)
from bijux_pollenomics.reporting.context.points.aadr import build_aadr_point_layer
from bijux_pollenomics.reporting.rendering.record_exports import serialize_sample_record


def sample(method: str, full_date: str = "900-1200 CE"):
    header = "Genetic ID\tMaster ID\tGroup ID\tLocality\tPolitical Entity\tLat.\tLong.\tPublication abbreviation\tFull Date\tDate mean in BP\tDate standard deviation in BP\tData type\tMolecular Sex\tMethod for Determining Date\n"
    row = f"vik_84005.SG\t6764\tG\tV\tSweden\t59\t18\tP\t{full_date}\t900\t87\tSG\tU\t{method}\n"
    return next(
        iter_homo_sapiens_samples_from_bytes(
            (header + row).encode(),
            dataset_name="1240k",
            source_release="v66",
            source_family="AADR",
            record_modality="sample",
            review_strength="unknown",
            provenance_quality="unknown",
        )
    )


def test_context_source_bounds_remain_caveated_through_public_consumers() -> None:
    row = sample("Context: Archaeological")
    chronology = row.chronology
    assert (row.time_start_bp, row.time_end_bp, row.time_mean_bp) == (750, 1050, 900)
    assert chronology.source_date_method == "Context: Archaeological"
    assert chronology.evidence_class == "archaeological_context_date"
    assert chronology.precision_posture == "contextual_interval"
    semantics = chronology.as_temporal_semantics(source_family="AADR")
    assert semantics["comparability_posture"] == "numeric_interval_with_caveat"
    layer = build_aadr_point_layer([row], version="v66")
    properties = layer["features"][0]
    assert (
        properties["temporal_semantics"]["comparability_posture"]
        == "numeric_interval_with_caveat"
    )
    assert (
        "not as a contextual" not in properties["temporal_semantics"]["comparison_note"]
    )
    exported = serialize_sample_record(row)
    assert (
        exported["sample_chronology"]["chronology"]["source_date_method"]
        == "Context: Archaeological"
    )
    from bijux_pollenomics.adna.domain.models.occurrence_support import (
        AdnaSampleChronologySupport,
    )

    reopened = AdnaSampleChronologySupport.from_dict(exported["sample_chronology"])
    assert reopened.chronology.source_date_method == chronology.source_date_method
    assert reopened.chronology.precision_posture == "contextual_interval"
    atlas = _atlas_public_chronology(_parse_chronology(chronology.as_dict()))
    assert atlas.source_date_method == chronology.source_date_method
    assert (atlas.time_start_bp, atlas.time_end_bp) == (750, 1050)


@pytest.mark.parametrize(
    "label",
    ["Viking Age", "circa 900-1200 CE", "900-1200 CE?", "2000-1000 BP", "1200-900 CE"],
)
def test_ambiguous_context_label_keeps_no_numeric_bounds(label: str) -> None:
    row = sample("Context: Archaeological", label)
    assert row.time_start_bp is None and row.time_end_bp is None
    assert (
        row.chronology.as_temporal_semantics(source_family="AADR")[
            "comparability_posture"
        ]
        == "contextual_label_only"
    )


def test_direct_and_unknown_method_controls() -> None:
    direct = sample("Direct: IntCal20")
    warning = sample("Direct (WARNING: MISSING LAB CODE): IntCal20")
    unknown = sample("")
    assert (direct.time_start_bp, direct.time_end_bp) == (726, 1074)
    assert direct.chronology.evidence_class == "direct_radiocarbon_date"
    assert (
        direct.chronology.as_temporal_semantics(source_family="AADR")[
            "comparability_posture"
        ]
        == "numeric_interval"
    )
    assert (
        warning.chronology.as_temporal_semantics(source_family="AADR")[
            "comparability_posture"
        ]
        == "numeric_interval_with_caveat"
    )
    assert unknown.time_start_bp is None and unknown.time_end_bp is None
    assert unknown.chronology.evidence_class == "unresolved"


def test_mismatched_methods_cannot_be_merged_into_a_direct_date() -> None:
    left = sample("Context: Archaeological")
    right = sample("Direct: IntCal20")
    for first, second in ((left, right), (right, left)):
        with pytest.raises(ValueError, match="different source date methods"):
            merge_duplicate_samples(first, second)
    merged = merge_duplicate_samples(left, replace(left, datasets=("ho",)))
    assert merged.chronology.source_date_method == left.chronology.source_date_method


def test_conflicting_context_mean_does_not_promote_source_range() -> None:
    from bijux_pollenomics.adna.species.homo_sapiens.dating import sample_chronology

    row = {
        "method": "Context: Archaeological",
        "full": "1900-1450 BCE",
        "mean": "2225",
        "sd": "130",
    }
    schema = {
        "date_method": "method",
        "full_date": "full",
        "date_mean_bp": "mean",
        "date_stddev_bp": "sd",
    }
    chronology = sample_chronology(row, schema)
    assert chronology.time_start_bp is None and chronology.time_end_bp is None
    assert chronology.refusal_reason_code == "source_date_mean_conflict"


@pytest.mark.parametrize(
    "method",
    [
        "Direct:",
        "Direct: unknown",
        "Direct: genetic inference",
        "Direct: IntCal20 on associated charcoal from the burial",
        "Direct: IntCal31",
        "Context:",
        "Context: molecular dating",
        "Context: Archaeological (unspecified associated material)",
        "",
    ],
)
def test_unsupported_method_text_never_promotes_a_numeric_date(method: str) -> None:
    row = sample(method)
    assert row.chronology.source_date_method == method
    assert row.chronology.evidence_class == "unresolved"
    assert row.time_start_bp is None and row.time_end_bp is None
    assert (
        row.chronology.as_temporal_semantics(source_family="AADR")[
            "comparability_posture"
        ]
        == "contextual_label_only"
    )


def test_known_context_and_qualified_direct_methods_keep_caveats() -> None:
    historical = sample("Context: Historical")
    assert historical.chronology.evidence_class == "historical_or_recent_date"
    assert historical.chronology.dating_basis == "historical_attribution"
    for method in (
        "Context: Direct dates from individuals at same site",
        "Context (WARNING: guess based on external source material)",
        "Direct: IntCal20 (R_Combine)",
        "Direct: Union of dates calibrated by IntCal20; R_combine chi-squared-test failed at P<0.000012",
    ):
        row = sample(method)
        assert (
            row.chronology.as_temporal_semantics(source_family="AADR")[
                "comparability_posture"
            ]
            == "numeric_interval_with_caveat"
        )
