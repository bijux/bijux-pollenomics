"""Native threshold, chronology and sample sequence boundaries."""

from __future__ import annotations

from dataclasses import replace

import pytest

from bijux_pollenomics.analysis.propagation.event_estimation import (
    estimate_first_observed,
)

from .event_samples import samples as _samples
from .network.support import event


@pytest.mark.parametrize(
    ("profile", "selected", "support"),
    (
        ("reported_positive_v1", 5500, ("sample:1",)),
        ("count_ge_3_v1", 5400, ("sample:2",)),
        ("two_consecutive_positive_v1", 5500, ("sample:1", "sample:2")),
    ),
)
def test_fixed_profiles_preserve_selected_sample_and_support(
    profile: str, selected: int, support: tuple[str, ...]
) -> None:
    result = estimate_first_observed(
        _samples(), event_template=event("template"), threshold_profile_id=profile
    )
    assert result.event is not None
    assert result.event.younger_bp == selected
    assert result.event.older_bp == selected
    assert result.event.event_type == "derived_first_observed"
    assert result.supporting_observation_ids == support
    assert result.event.observation_ids == support
    assert result.establishes_continuous_presence is False
    assert result.establishes_global_first is False


@pytest.mark.parametrize(
    ("mutation", "expected"),
    (
        ("null_age", "chronology_unresolved"),
        ("overlap", "chronology_order_indeterminate"),
        ("duplicate_position", "ambiguous_sample_order"),
        ("different_collection", "incompatible_sample_sequence"),
        ("different_unit", "incompatible_measurement_semantics"),
        ("site_envelope", "sample_level_sequence_required"),
    ),
)
def test_ambiguous_or_incompatible_sequences_refuse(
    mutation: str, expected: str
) -> None:
    samples = list(_samples())
    if mutation == "null_age":
        samples[1] = replace(
            samples[1],
            younger_bp=None,
            older_bp=None,
            comparability_status="unresolved",
        )
    elif mutation == "overlap":
        samples[1] = replace(samples[1], younger_bp=5400, older_bp=5700)
    elif mutation == "duplicate_position":
        samples[1] = replace(samples[1], sequence_position=0)
    elif mutation == "different_collection":
        samples[1] = replace(samples[1], collection_unit_id="other")
    elif mutation == "different_unit":
        samples[1] = replace(samples[1], source_unit="items")
    else:
        samples[1] = replace(samples[1], subject_granularity="site")
    result = estimate_first_observed(samples, event_template=event("template"))
    assert result.event is None
    assert result.reason_code == expected
    assert result.input_sample_count == 4


def test_intervening_negative_breaks_persistence_and_no_gap_is_filled() -> None:
    samples = tuple(
        replace(row, value=5 if index in (1, 3) else 0)
        for index, row in enumerate(_samples())
    )
    result = estimate_first_observed(
        samples,
        event_template=event("template"),
        threshold_profile_id="two_consecutive_positive_v1",
    )
    assert result.event is None
    assert result.reason_code == "insufficient_persistence"


def test_omitted_sample_positions_do_not_manufacture_adjacent_positives() -> None:
    samples = (_samples()[1], _samples()[3])
    result = estimate_first_observed(
        samples,
        event_template=event("template"),
        threshold_profile_id="two_consecutive_positive_v1",
    )
    assert result.event is None
    assert result.reason_code == "nonadjacent_sample_sequence"


def test_zero_bp_is_a_valid_sample_age_and_input_order_is_explicit() -> None:
    samples = tuple(
        replace(row, younger_bp=3 - index, older_bp=3 - index)
        for index, row in enumerate(_samples())
    )
    expected = estimate_first_observed(samples, event_template=event("template"))
    reversed_input = estimate_first_observed(
        tuple(reversed(samples)), event_template=event("template")
    )
    assert expected == reversed_input
    zero = estimate_first_observed((samples[-1],), event_template=event("template"))
    assert zero.event is not None
    assert zero.event.younger_bp == 0


def test_percentage_requires_native_denominator_and_profile_compatible_kind() -> None:
    samples = tuple(
        replace(
            row,
            measure_kind="percentage",
            source_unit="percent",
            percentage_denominator=100,
        )
        for row in _samples()
    )
    good = estimate_first_observed(
        samples,
        event_template=event("template"),
        threshold_profile_id="percentage_ge_1_v1",
    )
    assert good.event is not None
    unknown = estimate_first_observed(
        tuple(replace(row, percentage_denominator=None) for row in samples),
        event_template=event("template"),
        threshold_profile_id="percentage_ge_1_v1",
    )
    assert unknown.reason_code == "percentage_denominator_unknown"
    incompatible = estimate_first_observed(
        samples, event_template=event("template"), threshold_profile_id="count_ge_3_v1"
    )
    assert incompatible.reason_code == "incompatible_threshold_measure"


@pytest.mark.parametrize("value", (-1.0, float("inf"), 2.5))
def test_invalid_native_counts_are_not_coerced(value: float) -> None:
    with pytest.raises(ValueError):
        replace(_samples()[0], value=value)


def test_context_only_age_cannot_be_promoted_to_canonical() -> None:
    with pytest.raises(ValueError, match="comparability"):
        replace(_samples()[0], comparability_status="context_only")
    context = replace(
        _samples()[0],
        comparability_status="context_only",
        younger_bp=None,
        older_bp=None,
        source_age_value=5600,
        source_age_unit="uncalibrated_radiocarbon_bp",
    )
    result = estimate_first_observed((context,), event_template=event("template"))
    assert result.event is None
    assert result.reason_code == "chronology_unresolved"
    assert context.source_age_value == 5600
    assert context.source_age_unit == "uncalibrated_radiocarbon_bp"


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    (
        ("feature_key", "taxon:hordeum", "incompatible_sample_feature"),
        ("source_family", "different-source", "incompatible_sample_source_family"),
        ("source_snapshot_id", "stale-snapshot", "incompatible_sample_source_snapshot"),
    ),
)
@pytest.mark.parametrize("changed_position", (0, 1, 3))
def test_every_sample_must_belong_to_claimed_feature_and_source(
    field: str,
    value: str,
    reason: str,
    changed_position: int,
) -> None:
    samples = tuple(
        replace(
            row,
            feature_key=value if field == "feature_key" else row.feature_key,
            source_family=value if field == "source_family" else row.source_family,
            source_snapshot_id=value
            if field == "source_snapshot_id"
            else row.source_snapshot_id,
        )
        if index == changed_position
        else row
        for index, row in enumerate(_samples())
    )
    result = estimate_first_observed(samples, event_template=event("template"))
    assert result.event is None
    assert result.reason_code == reason
    assert result.input_sample_count == 4


@pytest.mark.parametrize(
    "field", ("feature_key", "source_family", "source_snapshot_id")
)
def test_native_ownership_fields_are_required_nonempty(field: str) -> None:
    with pytest.raises(ValueError, match="nonempty"):
        sample = _samples()[0]
        replace(
            sample,
            feature_key="" if field == "feature_key" else sample.feature_key,
            source_family="" if field == "source_family" else sample.source_family,
            source_snapshot_id=""
            if field == "source_snapshot_id"
            else sample.source_snapshot_id,
        )


@pytest.mark.parametrize(
    ("older_bounds", "younger_bounds", "accepted"),
    [
        ((2.5, 4.5), (0.0, 2.25), True),
        ((2.5, 4.5), (0.0, 2.5), False),
        ((2.5, 4.5), (2.25, 2.75), False),
        ((0.0, 2.25), (2.5, 4.5), False),
        ((0.0, 0.0), (0.0, 0.0), False),
    ],
)
def test_first_observed_requires_strict_older_sequence_without_boundary_overlap(
    older_bounds: tuple[float, float],
    younger_bounds: tuple[float, float],
    accepted: bool,
) -> None:
    original = _samples()
    samples = (
        replace(original[0], younger_bp=older_bounds[0], older_bp=older_bounds[1]),
        replace(original[1], younger_bp=younger_bounds[0], older_bp=younger_bounds[1]),
    )
    result = estimate_first_observed(samples, event_template=event("template"))
    assert (result.event is not None) is accepted
    if accepted:
        assert result.supporting_observation_ids == ("sample:1",)
    else:
        assert result.reason_code == "chronology_order_indeterminate"


@pytest.mark.parametrize(
    "profile",
    (
        "reported_positive_v1",
        "count_ge_3_v1",
        "percentage_ge_1_v1",
        "two_consecutive_positive_v1",
    ),
)
@pytest.mark.parametrize("identity_field", ("observation_id", "source_record_id"))
def test_canonical_identity_alias_refuses_the_entire_sample_sequence(
    profile: str, identity_field: str
) -> None:
    samples = list(_samples())
    if profile == "percentage_ge_1_v1":
        samples = [
            replace(
                row,
                measure_kind="percentage",
                source_unit="percent",
                percentage_denominator=100,
            )
            for row in samples
        ]
    duplicate = " \t" + getattr(samples[1], identity_field) + "\n"
    samples[2] = replace(samples[2], **{identity_field: duplicate})
    result = estimate_first_observed(
        samples, event_template=event("template"), threshold_profile_id=profile
    )
    assert result.reason_code == "ambiguous_sample_order"
    assert result.event is None
    assert result.input_sample_count == 4
    assert result.ordered_observation_ids == tuple(
        row.observation_id for row in samples
    )
    assert result.supporting_observation_ids == ()
    assert getattr(samples[2], identity_field) == getattr(samples[1], identity_field)


@pytest.mark.parametrize(
    "profile",
    (
        "reported_positive_v1",
        "count_ge_3_v1",
        "percentage_ge_1_v1",
        "two_consecutive_positive_v1",
    ),
)
def test_distinct_padded_sample_identities_preserve_the_canonical_result(
    profile: str,
) -> None:
    samples = _samples()
    if profile == "percentage_ge_1_v1":
        samples = tuple(
            replace(
                row,
                measure_kind="percentage",
                source_unit="percent",
                percentage_denominator=100,
            )
            for row in samples
        )
    padded = tuple(
        replace(
            row,
            observation_id=" \t" + row.observation_id + "\n",
            source_record_id="\n" + row.source_record_id + " ",
        )
        for row in samples
    )
    expected = estimate_first_observed(
        samples, event_template=event("template"), threshold_profile_id=profile
    )
    actual = estimate_first_observed(
        tuple(reversed(padded)),
        event_template=event("template"),
        threshold_profile_id=profile,
    )
    assert actual == expected
    assert actual.event is not None
    assert actual.event.source_record_id in {row.source_record_id for row in samples}
    assert actual.event.observation_ids == actual.supporting_observation_ids
    assert padded == samples


@pytest.mark.parametrize("identity_field", ("observation_id", "source_record_id"))
def test_sample_identity_rejects_blank_and_preserves_literal_internal_text(
    identity_field: str,
) -> None:
    sample = _samples()[0]
    with pytest.raises(ValueError, match="nonempty"):
        replace(
            sample,
            observation_id=" \t\n"
            if identity_field == "observation_id"
            else sample.observation_id,
            source_record_id=" \t\n"
            if identity_field == "source_record_id"
            else sample.source_record_id,
        )
    row = replace(
        sample,
        observation_id="  Sample : Ä  "
        if identity_field == "observation_id"
        else sample.observation_id,
        source_record_id="  Sample : Ä  "
        if identity_field == "source_record_id"
        else sample.source_record_id,
    )
    assert getattr(row, identity_field) == "Sample : Ä"


@pytest.mark.parametrize(
    "value", [10**400, -(10**400), True, float("inf"), float("nan")]
)
@pytest.mark.parametrize(
    "field", ["value", "percentage_denominator", "source_age_value"]
)
def test_unrepresentable_native_values_have_governed_refusals(
    field: str, value: object
) -> None:
    with pytest.raises(ValueError):
        replace(_samples()[0], **{field: value, "source_age_unit": "cal BP"})


def test_large_exact_count_remains_a_supported_integer() -> None:
    sample = replace(_samples()[0], value=2**53 + 1)
    assert sample.value == 2**53 + 1


@pytest.mark.parametrize("field", ["younger_bp", "older_bp"])
def test_unrepresentable_canonical_age_has_a_value_error(field: str) -> None:
    with pytest.raises(ValueError):
        replace(_samples()[0], **{field: 10**400})


def test_missing_detections_retain_all_persistent_first_observations() -> None:
    from itertools import product

    from bijux_pollenomics.analysis.propagation.event_estimation import (
        possible_persistent_starts,
    )

    ids = ("s1", "s2", "s3", "s4")
    for values in product((False, True, None), repeat=4):
        completions = product(
            *((False, True) if value is None else (value,) for value in values)
        )
        first = {
            next(
                (ids[index] for index in range(3) if row[index] and row[index + 1]),
                None,
            )
            for row in completions
        }
        observed, absent = possible_persistent_starts(ids, values)
        assert set(observed) == first - {None}
        assert absent == (None in first)
    assert possible_persistent_starts(ids, (True, None, False, True)) == (("s1",), True)
    with pytest.raises(ValueError):
        possible_persistent_starts(("s1", "s1"), (True, None))
    with pytest.raises(ValueError):
        possible_persistent_starts(("s1",), (1,))  # type: ignore[arg-type]
