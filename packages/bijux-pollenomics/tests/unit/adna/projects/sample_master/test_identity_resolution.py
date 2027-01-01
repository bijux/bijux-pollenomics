"""Repeated source rows cannot discharge sample identity obligations."""

from dataclasses import replace
from itertools import permutations
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.projects.sample_master.identity import (
    _deduplicate_sample_rows,
    _merge_sample_row_group,
)
from bijux_pollenomics.adna.projects.sample_master.models import (
    AdnaProjectSampleMasterRow,
)
from bijux_pollenomics.adna.workflow.normalization.samples import (
    _sample_record_is_admissible,
)


def sample(*, status="ambiguous", note="specimen ownership unresolved"):
    return AdnaProjectSampleMasterRow(
        species_latin_name="Capra hircus",
        species_common_name="goat",
        project_accession="PRJEB90141",
        repo_stable_sample_id="prjeb90141:sample-1",
        archive_native_sample_id="SAMEA1",
        paper_native_sample_label="specimen-1",
        supplementary_table_sample_label="specimen-1",
        preferred_sample_label="specimen-1",
        sample_basis="source_table",
        sample_evidence_status="direct_table_extracted",
        sample_lineage_path="data/adna/source.csv",
        sample_lineage_locator="row:1",
        sample_lineage_excerpt="literal source assertion",
        sample_identity_resolution=status,
        sample_ambiguity_note=note,
        locality_text="site one",
        political_entity="",
        latitude_text="",
        longitude_text="",
        chronology_text="100 BP",
    )


def admitted(row):
    return _sample_record_is_admissible(
        SimpleNamespace(
            sample_identity_resolution=row.sample_identity_resolution,
            sample_evidence_status=row.sample_evidence_status,
        )
    )


@pytest.mark.parametrize("status", ["ambiguous", "provisional", "final"])
def test_exact_duplicate_preserves_source_identity_and_admission(status):
    original = sample(status=status, note="unresolved" if status != "final" else "")
    (singleton,) = _deduplicate_sample_rows([original])
    (repeated,) = _deduplicate_sample_rows([original, original])
    assert repeated == singleton
    assert admitted(repeated) == admitted(singleton)


def test_unresolved_identity_survives_final_row_permutation_and_regrouping():
    unresolved = sample(note="source specimen has two possible owners")
    other = replace(
        unresolved,
        sample_identity_resolution="final",
        sample_ambiguity_note="",
        sample_lineage_locator="row:2",
    )
    later = replace(other, sample_lineage_locator="row:3")
    for group in permutations((unresolved, other, later)):
        merged = _merge_sample_row_group(list(group))
        assert merged.sample_identity_resolution == "ambiguous"
        assert "source specimen has two possible owners" in merged.sample_ambiguity_note
        assert not admitted(merged)
        regrouped = _merge_sample_row_group(
            [_merge_sample_row_group(list(group[:2])), group[2]]
        )
        assert regrouped.sample_identity_resolution == "ambiguous"
        assert (
            "source specimen has two possible owners" in regrouped.sample_ambiguity_note
        )
        assert not admitted(regrouped)


def test_provisional_obligation_survives_compatible_final_row():
    unresolved = sample(status="provisional", note="source evidence not yet resolved")
    final = replace(
        unresolved,
        sample_identity_resolution="final",
        sample_ambiguity_note="",
        sample_lineage_locator="row:2",
    )
    for group in ((unresolved, final), (final, unresolved)):
        result = _merge_sample_row_group(list(group))
        assert result.sample_identity_resolution == "provisional"
        assert "source evidence not yet resolved" in result.sample_ambiguity_note
        assert not admitted(result)


def test_compatible_final_sources_remain_final_and_conflicts_refuse():
    left = sample(status="final", note="")
    right = replace(left, sample_lineage_locator="row:2")
    assert admitted(_merge_sample_row_group([left, right]))
    for conflict in (
        replace(right, locality_text="other"),
        replace(right, chronology_text="200 BP"),
        replace(right, chronology_time_mean_bp=200),
    ):
        if conflict.chronology_time_mean_bp == 200:
            left = replace(left, chronology_time_mean_bp=100)
        result = _merge_sample_row_group([left, conflict])
        assert result.sample_identity_resolution == "ambiguous"
        assert not admitted(result)


def test_unknown_identity_status_remains_unadmitted_and_notes_are_preserved():
    unknown = sample(status="unrecognized", note="first source uncertainty")
    final = replace(
        unknown,
        sample_identity_resolution="final",
        sample_ambiguity_note="second source qualification",
        sample_lineage_locator="row:2",
    )
    for group in ((unknown, final), (final, unknown)):
        result = _merge_sample_row_group(list(group))
        assert result.sample_identity_resolution == "ambiguous"
        assert "first source uncertainty" in result.sample_ambiguity_note
        assert "second source qualification" in result.sample_ambiguity_note
        assert "unrecognized identity-resolution status" in result.sample_ambiguity_note
        assert not admitted(result)


def test_mixed_admission_evidence_cannot_be_promoted_by_source_order():
    recovered = sample(status="final", note="")
    unrecovered = replace(
        recovered,
        sample_evidence_status="not_yet_recoverable",
        sample_lineage_locator="row:2",
    )
    for group in ((recovered, unrecovered), (unrecovered, recovered)):
        merged = _merge_sample_row_group(list(group))
        assert not admitted(merged)
        assert merged.sample_identity_resolution == "ambiguous"
        assert "sample evidence" in merged.sample_ambiguity_note


def test_distinct_recovered_evidence_can_remain_final_in_either_order():
    archive = replace(
        sample(status="final", note=""), sample_evidence_status="archive_native"
    )
    table = replace(
        archive,
        sample_evidence_status="direct_table_extracted",
        sample_lineage_locator="row:2",
    )
    for group in ((archive, table), (table, archive)):
        merged = _merge_sample_row_group(list(group))
        assert merged.sample_identity_resolution == "final"
        assert admitted(merged)


def test_sample_merger_and_normalizer_share_recovered_evidence_policy():
    from bijux_pollenomics.adna.domain.sample_evidence import (
        RECOVERED_SAMPLE_EVIDENCE_STATUSES,
    )
    from bijux_pollenomics.adna.workflow.normalization import (
        RECOVERED_SAMPLE_EVIDENCE_STATUSES as exposed,
    )

    assert exposed is RECOVERED_SAMPLE_EVIDENCE_STATUSES
    assert {
        "archive_native",
        "article_text_extracted",
        "direct_table_extracted",
    } == RECOVERED_SAMPLE_EVIDENCE_STATUSES


def test_distinct_ambiguity_notes_survive_permutations_and_regrouping():
    rows = (
        sample(note="zeta source concern"),
        replace(sample(note="alpha source concern"), sample_lineage_locator="row:2"),
        replace(sample(note="beta source concern"), sample_lineage_locator="row:3"),
    )
    direct = _merge_sample_row_group(list(rows))
    for group in permutations(rows):
        whole = _merge_sample_row_group(list(group))
        regrouped = _merge_sample_row_group(
            [_merge_sample_row_group(list(group[:2])), group[2]]
        )
        assert whole.sample_ambiguity_note == direct.sample_ambiguity_note
        for source in rows:
            assert source.sample_ambiguity_note in regrouped.sample_ambiguity_note
        assert not admitted(regrouped)


def test_literal_note_delimiters_are_preserved_as_source_text():
    literal = "a source literally says 'alpha || zeta'; ownership remains unresolved."
    rows = (
        sample(note=literal),
        replace(sample(note="middle source concern"), sample_lineage_locator="row:2"),
        replace(sample(note="third source concern"), sample_lineage_locator="row:3"),
    )
    for group in permutations(rows):
        whole = _merge_sample_row_group(list(group))
        regrouped = _merge_sample_row_group(
            [_merge_sample_row_group(list(group[:2])), group[2]]
        )
        assert literal in whole.sample_ambiguity_note
        assert literal in regrouped.sample_ambiguity_note
        assert not admitted(whole)
        assert not admitted(regrouped)


def test_undated_duplicate_cannot_supply_the_selected_date_method() -> None:
    dated = replace(
        sample(status="final", note=""),
        chronology_text="100 BP",
        chronology_dating_basis="archaeological context",
        chronology_evidence_class="archaeological_context",
        chronology_precision_posture="contextual_interval",
    )
    undated = replace(
        dated,
        chronology_text="",
        chronology_dating_basis="direct radiocarbon",
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_precision_posture="sample_precise_point",
        sample_lineage_locator="row:2",
    )
    for group in ((dated, undated), (undated, dated)):
        result = _merge_sample_row_group(list(group))
        assert result.chronology_text == "100 BP"
        assert result.chronology_dating_basis == "archaeological context"
        assert result.chronology_evidence_class == "archaeological_context"
        assert result.chronology_precision_posture == "contextual_interval"
        assert (
            "Undated source-row chronology qualifications"
            in result.sample_ambiguity_note
        )
        assert result.sample_identity_resolution == "final"


def test_undated_method_does_not_fill_missing_qualification_of_dated_row() -> None:
    dated = replace(
        sample(status="final", note=""),
        chronology_text="100 BP",
        chronology_evidence_class="",
        chronology_dating_basis="",
        chronology_precision_posture="",
    )
    undated = replace(
        dated,
        chronology_text="",
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_dating_basis="radiocarbon",
        chronology_precision_posture="sample_precise_point",
        sample_lineage_locator="row:2",
    )
    for group in ((dated, undated), (undated, dated)):
        result = _merge_sample_row_group(list(group))
        assert result.chronology_evidence_class == "unresolved"
        assert result.chronology_dating_basis == ""
        assert result.chronology_precision_posture == "unresolved"
        assert "row:1" in result.sample_lineage_locator
        assert "row:2" in result.sample_lineage_locator


@pytest.mark.parametrize("other_date", ["200 BP", "100 BP"])
def test_dated_rows_do_not_borrow_another_rows_qualification(other_date: str) -> None:
    first = replace(
        sample(status="final", note=""),
        chronology_text="100 BP",
        chronology_dating_basis="",
        chronology_evidence_class="",
        chronology_precision_posture="",
    )
    second = replace(
        first,
        chronology_text=other_date,
        chronology_dating_basis="direct radiocarbon",
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_precision_posture="sample_precise_point",
        sample_lineage_locator="row:2",
    )
    for group in ((first, second), (second, first)):
        result = _merge_sample_row_group(list(group))
        assert result.chronology_dating_basis == ""
        assert result.chronology_evidence_class == "unresolved"
        assert result.chronology_precision_posture == "unresolved"
        assert "Chronology qualifications withheld" in result.sample_ambiguity_note
        later = _merge_sample_row_group([result, second])
        assert later.chronology_evidence_class == "unresolved"
        assert "Chronology qualifications withheld" in later.sample_ambiguity_note
    third = replace(first, sample_lineage_locator="row:3")
    for group in permutations((first, second, third)):
        direct = _merge_sample_row_group(list(group))
        regrouped = _merge_sample_row_group(
            [_merge_sample_row_group(list(group[:2])), group[2]]
        )
        assert direct.chronology_evidence_class == "unresolved"
        assert regrouped.chronology_evidence_class == "unresolved"
        assert "Chronology qualifications withheld" in regrouped.sample_ambiguity_note


def test_conflicting_date_methods_remain_unresolved_in_chronology_resolver() -> None:
    from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
        _resolve_chronology_source,
    )

    first = replace(sample(status="final", note=""), chronology_text="100 BP")
    second = replace(
        first,
        chronology_dating_basis="radiocarbon",
        chronology_evidence_class="direct_radiocarbon_date",
        chronology_precision_posture="sample_precise_point",
        sample_lineage_locator="row:2",
    )
    for group in ((first, second), (second, first)):
        merged = _merge_sample_row_group(list(group))
        resolved = _resolve_chronology_source(
            master_row=merged, site_row=None, dating_basis="radiocarbon"
        )
        assert resolved.chronology_evidence_class == "unresolved"
        assert resolved.chronology_precision_posture == "unresolved"


def test_compatible_date_rows_retain_their_own_qualification() -> None:
    first = replace(
        sample(status="final", note=""),
        chronology_dating_basis="archaeological context",
        chronology_evidence_class="archaeological_context",
        chronology_precision_posture="contextual_interval",
    )
    second = replace(first, sample_lineage_locator="row:2")
    for group in ((first, second), (second, first)):
        result = _merge_sample_row_group(list(group))
        assert result.chronology_dating_basis == first.chronology_dating_basis
        assert result.chronology_evidence_class == first.chronology_evidence_class
        assert result.chronology_precision_posture == first.chronology_precision_posture


def test_literal_source_note_does_not_control_chronology_qualification() -> None:
    literal = (
        "Chronology qualifications withheld because source date ownership or "
        "qualification differs."
    )
    first = replace(
        sample(status="final", note=literal),
        chronology_dating_basis="archaeological context",
        chronology_evidence_class="archaeological_context",
        chronology_precision_posture="contextual_interval",
    )
    second = replace(first, sample_lineage_locator="row:2")
    for group in ((first, second), (second, first)):
        result = _merge_sample_row_group(list(group))
        assert result.chronology_dating_basis == "archaeological context"
        assert result.chronology_evidence_class == "archaeological_context"
        assert result.chronology_precision_posture == "contextual_interval"
        assert literal in result.sample_ambiguity_note
