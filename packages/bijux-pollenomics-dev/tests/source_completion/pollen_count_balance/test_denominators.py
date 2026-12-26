"""Percentage constraints do not recover a unique original pollen sum."""

import pytest

from bijux_pollenomics_dev.source_completion.pollen_count_balance.denominators import (
    combine_scan_totals,
    dataset_constraints,
    declared_sum_account,
    percentage_candidates,
)


def test_rounded_percentage_can_have_multiple_denominators() -> None:
    assert percentage_candidates(
        1, "1", 0, (80, 100, 120, 200), rounding="half_even"
    ) == (80, 100, 120)


def test_declared_half_even_ties_are_exact() -> None:
    assert percentage_candidates(1, "0", 0, (200,), rounding="half_even") == (200,)
    assert percentage_candidates(1, "1", 0, (200,), rounding="half_even") == ()


@pytest.mark.parametrize("rounding", ["unknown", "half_up", ""])
def test_unknown_rounding_cannot_select_a_sum(rounding: str) -> None:
    with pytest.raises(ValueError):
        percentage_candidates(1, "1", 0, (100,), rounding=rounding)


def test_shared_and_distinct_supplementary_denominators() -> None:
    assert (
        combine_scan_totals(100, 5, source_protocol="receipt", shared_denominator=True)
        == 105
    )
    assert (
        combine_scan_totals(100, 5, source_protocol="receipt", shared_denominator=False)
        is None
    )
    assert (
        combine_scan_totals(100, 5, source_protocol=None, shared_denominator=True)
        is None
    )
    assert (
        combine_scan_totals(100, 5, source_protocol=None, shared_denominator=None)
        is None
    )


def test_source_note_assumed_sum_is_not_a_measured_denominator() -> None:
    note = (
        "Data were digitized from the pollen diagram in Figure 1, von Post (1918). "
        "According to the text, the pollen sum included all trees except Corylus, whose percentages "
        "were based on the sum of the other types. The raw digitized tree sums, which varied from "
        "94.5-100.5%, were adjusted to sum to 100%. These percentages were multiplied times a "
        "pollen sum of 200 to back calculate the counts. The actual pollen sums were not indicated "
        "on the pollen diagram or in the text."
    )
    dataset = {
        "dataset_id": "neotoma:dataset:44727",
        "collection_unit_id": "unit",
        "site_id": "site",
        "country_code": "SE",
        "source_payload": {"datasetnotes": note},
    }
    row = dataset_constraints(dataset, has_digitized=True)
    assert row["source_backcalculation_sum"] == 200
    assert row["original_terrestrial_sum"] is None
    assert row["denominator_admission"] == "not_admitted"
    assert row["source_tree_sum_excludes_corylus"] is True
    dataset["dataset_id"] = "another-dataset"
    assert (
        dataset_constraints(dataset, has_digitized=True)["source_backcalculation_sum"]
        is None
    )


def test_explicit_marker_identity_does_not_change_declared_terrestrial_percentages() -> (
    None
):
    counts = {
        "control:taxon:betula": 2,
        "control:taxon:poaceae": 3,
        "control:taxon:lycopodium-marker": 0,
        "control:taxon:aquatic": 4,
        "control:taxon:spore": 5,
        "control:taxon:unidentified": 6,
    }
    roles = {
        "control:taxon:betula": "terrestrial",
        "control:taxon:poaceae": "terrestrial",
        "control:taxon:lycopodium-marker": "exotic_marker",
        "control:taxon:aquatic": "aquatic",
        "control:taxon:spore": "spore",
        "control:taxon:unidentified": "unidentified",
    }
    before = declared_sum_account(
        counts, roles, protocol_evidence_id="synthetic-terrestrial-counting-protocol"
    )
    counts["control:taxon:lycopodium-marker"] = 1000
    after = declared_sum_account(
        counts, roles, protocol_evidence_id="synthetic-terrestrial-counting-protocol"
    )
    assert (
        before["terrestrial_percentages"]
        == after["terrestrial_percentages"]
        == {"control:taxon:betula": "40", "control:taxon:poaceae": "60"}
    )
    assert before["terrestrial_sum"] == after["terrestrial_sum"] == 5
    assert after["reported_total"] - before["reported_total"] == 1000
    assert after["count_sums_by_declared_role"] == {
        "terrestrial": 5,
        "aquatic": 4,
        "spore": 5,
        "exotic_marker": 1000,
        "unidentified": 6,
    }
    assert (
        after["scope"]
        == "conditional_declared_definition_not_an_authenticated_original_sum"
    )


def test_missing_component_definition_cannot_form_a_terrestrial_sum() -> None:
    with pytest.raises(ValueError, match="exhaustive identified"):
        declared_sum_account(
            {"taxon": 3}, {}, protocol_evidence_id="synthetic-protocol"
        )
