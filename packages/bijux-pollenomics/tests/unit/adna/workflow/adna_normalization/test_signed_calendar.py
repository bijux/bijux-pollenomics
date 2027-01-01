"""Signed calendar source values remain distinct from query-domain admission."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics.adna.domain.models import (
    AdnaChronology,
    AdnaCoordinate,
    AdnaLocalityIdentity,
    AdnaSampleIdentity,
    AdnaSampleRecord,
    AdnaSiteEvidenceRecord,
)
from bijux_pollenomics.adna.projects.evidence.chronology import (
    AdnaProjectSampleChronologyRow,
)
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _site_chronology,
)
from bijux_pollenomics.adna.projects.registry.samples import AdnaCuratedSampleRow
from bijux_pollenomics.adna.projects.sample_master.tables.european_cats.chronology import (
    _calendar_union_bp,
    _calendar_union_label,
)
from bijux_pollenomics.adna.workflow.normalization.chronology import (
    _aggregate_locality_chronology,
    normalize_chronology_text,
    normalize_explicit_bp_window,
)
from bijux_pollenomics.adna.workflow.normalization.models import AdnaProjectSummary
from bijux_pollenomics.adna.workflow.runtime import (
    AdnaSampleQuery,
    sample_matches_query,
)
from bijux_pollenomics.core.temporal_semantics import (
    InvalidBpIntervalError,
    admit_bp_interval,
)


@pytest.mark.parametrize(
    ("source_text", "expected"),
    [
        ("1949 CE", (1, 1)),
        ("1950 CE", (0, 0)),
        ("1955 CE", (-5, -5)),
        ("2014 CE", (-64, -64)),
        ("1955-2014 CE", (-64, -5)),
        ("2014-1955 CE", (-64, -5)),
        ("1940-2014 CE", (-64, 10)),
        ("1 BCE", (1950, 1950)),
        ("1 CE", (1949, 1949)),
    ],
)
def test_calendar_normalization_preserves_sign_and_endpoint_order(
    source_text: str, expected: tuple[int, int]
) -> None:
    chronology = normalize_chronology_text(source_text, dating_basis="calendar")
    assert (chronology.time_start_bp, chronology.time_end_bp) == expected
    assert chronology.original_text == source_text


def test_primary_cat_calendar_endpoints_survive_without_probability_inference() -> None:
    # Primary Table S1 row 200 and S5 row 34 repeat one BAY01 specimen excluded from deep sequencing.
    source_text = "1955AD (95.4%) 2014AD"
    assert _calendar_union_bp(source_text) == (-64, -5)
    label = _calendar_union_label(source_text)
    assert label == "-64--5 BP"
    normalized = normalize_chronology_text(label, dating_basis="source_calendar")
    assert (normalized.time_start_bp, normalized.time_end_bp) == (-64, -5)


@pytest.mark.parametrize(
    ("source_text", "expected", "stddev"),
    [
        ("-50 BP", (-50, -50), ""),
        ("-5 ± 2 BP", (-5, -5), "2"),
        ("-5 +/- 2 BP", (-5, -5), "2"),
        ("-64--5 BP", (-64, -5), ""),
        ("100 - -200 BP", (-200, 100), ""),
        ("-50-10 BP", (-50, 10), ""),
        ("5500 BP", (5500, 5500), ""),
        ("+123 BP", (123, 123), ""),
        ("(123 BP)", (123, 123), ""),
    ],
)
def test_source_bp_parsing_does_not_discard_a_negative_sign(
    source_text: str, expected: tuple[int, int], stddev: str
) -> None:
    chronology = normalize_chronology_text(
        source_text, dating_basis="source_bp_unknown_age_scale"
    )
    assert (chronology.time_start_bp, chronology.time_end_bp) == expected
    assert chronology.date_stddev_bp == stddev
    assert chronology.dating_basis == "source_bp_unknown_age_scale"


@pytest.mark.parametrize(
    ("source_text", "expected", "stddev"),
    [
        ("123456 BP", (123456, 123456), ""),
        ("-123456 BP", (-123456, -123456), ""),
        ("123456 ± 123456 BP", (123456, 123456), "123456"),
        ("-123456 +/- 123456 BP", (-123456, -123456), "123456"),
        ("-123456--123455 BP", (-123456, -123455), ""),
        ("123456 BCE", (125405, 125405), ""),
        ("123456 CE", (-121506, -121506), ""),
    ],
)
def test_wide_source_numbers_are_not_truncated(
    source_text: str, expected: tuple[int, int], stddev: str
) -> None:
    chronology = normalize_chronology_text(source_text)
    assert (chronology.time_start_bp, chronology.time_end_bp) == expected
    assert chronology.date_stddev_bp == stddev


@pytest.mark.parametrize(
    "source_text",
    [
        "1234567890 BP",
        "-1234567890 BP",
        "1 ± 1234567890 BP",
        "1234567890 ± 1 BP",
        "1234567890-1234567891 BP",
        "1234567890 BCE",
        "1234567890 CE",
    ],
)
def test_unsupported_width_does_not_fall_through_to_a_partial_match(
    source_text: str,
) -> None:
    chronology = normalize_chronology_text(source_text)
    assert chronology.original_text == source_text
    assert chronology.time_start_bp is None
    assert chronology.time_end_bp is None
    assert chronology.time_mean_bp is None
    assert (
        chronology.refusal_reason_code == "source_chronology_numeric_width_unsupported"
    )


@pytest.mark.parametrize("source_text", ["100 ± -2 BP", "100 +/- -2 BP"])
def test_unparsed_uncertainty_is_not_misread_as_a_point(source_text: str) -> None:
    chronology = normalize_chronology_text(source_text)
    assert chronology.time_start_bp is None
    assert chronology.time_end_bp is None
    assert chronology.refusal_reason_code == "source_chronology_uncertainty_unparsed"


@pytest.mark.parametrize(
    "source_text",
    [
        "1.5 BP",
        "-1.5 BP",
        "1.5 ± 2 BP",
        "100,000 BP",
        "12e3 BP",
        "-123456 BCE",
        "-1-2 BCE",
        "-1 - 2 BCE",
        "1.5-2 BCE",
        "−123 BP",
        "- 123 BP",
        "1/2 BP",
        "1 000 BP",
        "100 -- 200 BP",
        "1 000 ± 2 BP",
        "1/2 ± 2 BP",
        "- 123 ± 2 BP",
        "−123 ± 2 BP",
        "1/2-100 BCE",
        "1/2-100 CE",
        "1 000-2000 BCE",
        "10^3 BP",
        "1:2 BP",
        "10×3 BP",
        "100–200 BP",
        "100–200 BCE",
        "6000-5700/5600 BCE",
        "100 0000 BP",
        "100 2000 BCE",
        "5⁄2 BP",
        "100〜200 BP",
        "123'456 BP",
        "sample1/2 BP",
        "sample1.5 BP",
        "+1-+2 BP",
        "1-+2 BP",
        "(1)-2 BP",
        "(1)-2 BCE",
        "100(200 BP",
        "100[200 BP",
        "100{200 BP",
        "100 (200 BP)",
    ],
)
def test_unsupported_numeric_forms_never_become_partial_dates(source_text: str) -> None:
    chronology = normalize_chronology_text(source_text)
    assert chronology.time_start_bp is None
    assert chronology.time_end_bp is None
    assert (
        chronology.refusal_reason_code == "source_chronology_numeric_form_unsupported"
    )


def test_cat_signed_point_roundtrip_remains_negative() -> None:
    label = _calendar_union_label("2000AD")
    assert label == "-50 BP"
    chronology = normalize_chronology_text(label, dating_basis="calendar")
    assert chronology.time_start_bp == chronology.time_end_bp == -50


@pytest.mark.parametrize("source_text", ["modern", "20th century", "103.26±0.27pMC"])
def test_missing_calendar_endpoints_remain_unknown(source_text: str) -> None:
    assert _calendar_union_bp(source_text) is None
    chronology = normalize_chronology_text(source_text)
    assert chronology.time_start_bp is None
    assert chronology.time_end_bp is None


@pytest.mark.parametrize("source_text", [">-50 BP", "≤-5 BP"])
def test_censored_signed_source_claim_is_not_a_point(source_text: str) -> None:
    chronology = normalize_chronology_text(source_text)
    assert chronology.time_start_bp is None
    assert chronology.time_end_bp is None


@pytest.mark.parametrize("interval", [(-64, -5), (-64, 10), (-50, -50)])
def test_signed_source_bounds_do_not_enter_nonnegative_temporal_queries(
    interval: tuple[int, int],
) -> None:
    admission = admit_bp_interval(*interval)
    assert not admission.admitted
    assert admission.refusal_reason_code == "negative_bp"
    with pytest.raises(InvalidBpIntervalError):
        AdnaSampleQuery(time_start_bp=interval[0], time_end_bp=interval[1]).normalized()
    sample = AdnaSampleRecord(
        identity=AdnaSampleIdentity("test", "sample", ("sample",)),
        locality_identity=AdnaLocalityIdentity("test", "site", "site", None, ("site",)),
        species_latin_name="Equus caballus",
        species_common_name="horse",
        source_family="test",
        source_release="test",
        record_modality="metadata_only",
        review_strength="test",
        provenance_quality="test",
        master_id="sample",
        group_id="group",
        locality="site",
        political_entity=None,
        coordinates=AdnaCoordinate(None, None, "", ""),
        publication="test",
        year_first_published="",
        full_date="",
        chronology=AdnaChronology("signed source", interval[0], interval[1], None),
        data_type="genome",
        molecular_sex="U",
        datasets=("test",),
    )
    query = AdnaSampleQuery(time_start_bp=0, time_end_bp=100).normalized()
    assert not sample_matches_query(sample, query)


def test_actual_1950_reference_point_remains_admissible() -> None:
    chronology = normalize_chronology_text("1950 CE", dating_basis="calendar")
    assert admit_bp_interval(chronology.time_start_bp, chronology.time_end_bp).admitted


@pytest.mark.parametrize("invalid", [True, False, 1.5, "1", [1], {"age": 1}])
@pytest.mark.parametrize("position", [0, 1])
def test_structured_bp_endpoints_refuse_non_integer_values(
    invalid: object, position: int
) -> None:
    endpoints: list[object] = [1, 2]
    endpoints[position] = invalid
    with pytest.raises(ValueError, match="integer"):
        normalize_explicit_bp_window(cast(int, endpoints[0]), cast(int, endpoints[1]))


def test_structured_bp_endpoints_keep_signed_values_and_missing_fallback() -> None:
    for start, end in ((1, 2), (-5, -2), (-2, 2)):
        chronology = normalize_explicit_bp_window(start, end)
        assert (chronology.time_start_bp, chronology.time_end_bp) == (start, end)
    with pytest.raises(ValueError, match="both"):
        normalize_explicit_bp_window(None, 2)
    with pytest.raises(ValueError, match="younger-to-older"):
        normalize_explicit_bp_window(3, 2)
    missing = _site_chronology(
        cast(
            AdnaSiteEvidenceRecord,
            SimpleNamespace(time_start_bp=None, time_end_bp=2, chronology_text=""),
        ),
        dating_basis="bp_window",
    )
    assert missing.time_start_bp is None and missing.time_end_bp is None


@pytest.mark.parametrize("start,end", [(True, 2), (1, True), (True, None)])
def test_structured_bp_site_consumer_refuses_bad_endpoints(
    start: object, end: object
) -> None:
    site = cast(
        AdnaSiteEvidenceRecord,
        SimpleNamespace(time_start_bp=start, time_end_bp=end, chronology_text=""),
    )
    with pytest.raises(ValueError, match="integer"):
        _site_chronology(site, dating_basis="bp_window")


def test_structured_bp_locality_consumer_rejects_boolean_before_minimum() -> None:
    sample_rows = cast(
        tuple[AdnaCuratedSampleRow, ...],
        (SimpleNamespace(stable_sample_id="a"), SimpleNamespace(stable_sample_id="b")),
    )
    rows = {
        "a": SimpleNamespace(time_start_bp=True, time_end_bp=2, chronology_text=""),
        "b": SimpleNamespace(time_start_bp=0, time_end_bp=3, chronology_text=""),
    }
    with pytest.raises(ValueError, match="integer"):
        _aggregate_locality_chronology(
            sample_rows=sample_rows,
            chronology_lookup=cast(dict[str, AdnaProjectSampleChronologyRow], rows),
            fallback_text="",
            fallback_start_bp=None,
            fallback_end_bp=None,
            dating_basis="bp_window",
        )


@pytest.mark.parametrize("source", ["sample", "chronology"])
def test_structured_bp_sample_consumer_rejects_before_published_wording(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, source: str
) -> None:
    from bijux_pollenomics.adna.workflow.normalization import samples

    row = SimpleNamespace(
        project_accession="TEST",
        stable_sample_id="sample",
        time_start_bp=True if source == "sample" else 1,
        time_end_bp=None,
    )
    chronology = SimpleNamespace(
        repo_stable_sample_id="sample", time_start_bp=True, time_end_bp=None
    )
    monkeypatch.setattr(samples, "resolve_species_definition", lambda _: object())
    monkeypatch.setattr(samples, "_sample_record_is_admissible", lambda _: True)
    monkeypatch.setattr(
        samples, "build_species_curated_sample_rows", lambda *a, **k: (row,)
    )
    monkeypatch.setattr(
        samples,
        "build_project_sample_chronology_rows",
        lambda *a, **k: (chronology,) if source == "chronology" else (),
    )

    def premature_wording(*args: object, **kwargs: object) -> str:
        raise AssertionError("Invalid endpoints reached source wording")

    monkeypatch.setattr(samples, "published_wording", premature_wording)
    with pytest.raises(ValueError, match="integer"):
        samples._build_sample_records(
            "species",
            cast(
                tuple[AdnaProjectSummary, ...],
                (SimpleNamespace(project_accession="TEST"),),
            ),
            output_root=tmp_path,
        )


def test_locality_refuses_inverted_sample_even_inside_valid_envelope() -> None:
    samples = cast(
        tuple[AdnaCuratedSampleRow, ...],
        (
            SimpleNamespace(stable_sample_id="valid"),
            SimpleNamespace(stable_sample_id="inverted"),
        ),
    )
    rows = {
        "valid": SimpleNamespace(time_start_bp=10, time_end_bp=50, chronology_text=""),
        "inverted": SimpleNamespace(
            time_start_bp=30, time_end_bp=20, chronology_text=""
        ),
    }
    with pytest.raises(ValueError, match="Sample BP windows must be ordered"):
        _aggregate_locality_chronology(
            sample_rows=samples,
            chronology_lookup=cast(dict[str, AdnaProjectSampleChronologyRow], rows),
            fallback_text="",
            fallback_start_bp=None,
            fallback_end_bp=None,
            dating_basis="bp_window",
        )
