"""Measured zero, missing rows and declared observation processes are distinct."""

from __future__ import annotations

from decimal import Decimal
import math

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.effort import (
    assess_effort,
    binomial_detection,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.persistence import (
    shared_reporting_outcomes,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.reporting import (
    ReportingConvention,
    endpoint_state,
    reporting_state,
)


def test_removing_explicit_zero_is_unknown_without_complete_protocol() -> None:
    assert reporting_state(present=True, value=0)["status"] == "recorded_zero"
    assert reporting_state(present=False, value=None)["status"] == "unreported"
    no_effort = ReportingConvention(
        "synthetic", "one", complete_target_list=True, implicit_zeros=True
    )
    assert (
        reporting_state(present=False, value=None, convention=no_effort)["status"]
        == "unreported"
    )
    complete = ReportingConvention(
        "synthetic",
        "one",
        complete_target_list=True,
        implicit_zeros=True,
        independent_trials=100,
    )
    assert (
        reporting_state(present=False, value=None, convention=complete)["status"]
        == "implicit_zero"
    )
    assert (
        reporting_state(
            present=False, value=None, convention=complete, panel_present=False
        )["status"]
        == "unavailable"
    )


@pytest.mark.parametrize(
    "value", [False, True, float("nan"), float("inf"), Decimal("NaN"), "invalid", -1]
)
def test_bad_or_negative_report_is_not_zero(value: object) -> None:
    assert reporting_state(present=True, value=value)["status"] == "unavailable"


def test_denial_does_not_decode_or_expose_source_value() -> None:
    class Forbidden:
        def __str__(self) -> str:
            pytest.fail("denied value was decoded")

    state = reporting_state(present=True, value=Forbidden(), source_permitted=False)
    assert (
        state["reported_value"] is None
        and state["reason"] == "source_count_use_refused"
    )


def test_unmeasured_protocol_does_not_erase_an_explicit_source_cell() -> None:
    excluded = ReportingConvention("synthetic-method", "one", measured=False)
    assert (
        reporting_state(present=False, value=None, convention=excluded)["status"]
        == "not_measured"
    )
    state = reporting_state(present=True, value=2, convention=excluded)
    assert state["status"] == "ambiguous" and state["reported_value"] == "2"
    for value in (None, "not-a-number"):
        malformed = reporting_state(present=True, value=value, convention=excluded)
        assert malformed["status"] == "ambiguous"
        assert (
            malformed["reason"] == "reported_cell_conflicts_with_unmeasured_convention"
        )
        assert malformed["reported_value"] is None
    assert (
        reporting_state(present=True, value=2, panel_present=False)["status"]
        == "ambiguous"
    )


def test_within_core_method_change_is_not_a_zero_or_ecological_change() -> None:
    old = ReportingConvention("synthetic-grass-only-list", "old-method", measured=False)
    old_state = reporting_state(present=False, value=None, convention=old)["status"]
    new_state = reporting_state(present=True, value=2)["status"]
    assert endpoint_state([old_state]) == "unresolved_reporting"
    assert endpoint_state([new_state]) == "reported_detection"
    assert assess_effort(0.01, old)["probability"] is None


def test_below_limit_requires_its_explicit_source_limit() -> None:
    missing = reporting_state(present=True, value=None, reported_below_limit=True)
    assert missing["status"] == "unavailable"
    model = ReportingConvention("synthetic-limit", "one", reported_limit="2")
    assert (
        reporting_state(
            present=True, value=None, reported_below_limit=True, convention=model
        )["status"]
        == "below_limit"
    )


def test_equal_proportions_different_effort_and_one_percent_control() -> None:
    low = binomial_detection(0.01, 100)
    high = binomial_detection(0.01, 1000)
    assert low == pytest.approx(1 - 0.99**100, rel=1e-13)
    assert high > low
    assert binomial_detection(0, 100) == 0 and binomial_detection(1, 100) == 1
    assert assess_effort(0.01, None)["probability"] is None
    reporting_only = ReportingConvention("synthetic", "one", complete_target_list=True)
    assert (
        assess_effort(0.01, reporting_only)["status"]
        == "unavailable_independent_counting_effort"
    )
    eligible = ReportingConvention(
        "synthetic", "one", complete_target_list=True, independent_trials=100
    )
    assert assess_effort(None, eligible)["status"] == "unavailable_target_proportion"
    assert assess_effort(0.01, eligible)["probability"] == low


@pytest.mark.parametrize(
    "proportion,trials",
    [
        (True, 100),
        (float("nan"), 100),
        (math.inf, 100),
        (-0.1, 100),
        (1.1, 100),
        (0.01, True),
        (0.01, 0),
        (0.01, 1.5),
    ],
)
def test_binomial_model_refuses_invalid_numeric_domain(
    proportion: float, trials: int
) -> None:
    with pytest.raises(ValueError):
        binomial_detection(proportion, trials)


def test_shared_protocol_is_one_choice_for_both_endpoints() -> None:
    samples = [("shared", "unreported", 0), ("shared", "unreported", 1)]
    assert shared_reporting_outcomes(samples, None, evidence_reference=None)[
        "status"
    ].startswith("refused")
    result = shared_reporting_outcomes(
        samples,
        {"shared": ("unreported", "implicit_zero")},
        evidence_reference="synthetic-complete-list-and-effort-assumptions",
    )
    assert len(result["witnesses"]) == 2
    assert all(
        row["endpoint_reporting_states"][0] == row["endpoint_reporting_states"][1]
        for row in result["witnesses"]
    )
    assert (
        shared_reporting_outcomes(
            samples, {"foreign": ("implicit_zero",)}, evidence_reference="synthetic"
        )["patterns"]
        is None
    )


def test_empty_or_one_sided_protocol_model_is_not_a_witness() -> None:
    assert (
        shared_reporting_outcomes([], {}, evidence_reference="synthetic")["status"]
        == "refused_no_paired_sample_roster"
    )
    assert (
        shared_reporting_outcomes(
            [("one", "unreported", 0)],
            {"one": ("implicit_zero",)},
            evidence_reference="synthetic",
        )["patterns"]
        is None
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"independent_trials": True},
        {"implicit_zeros": True},
        {"complete_target_list": 1},
        {"reported_limit": "NaN"},
    ],
)
def test_reporting_convention_requires_its_declared_domain(
    fields: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        ReportingConvention("synthetic", "one", **fields)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "value,status",
    [
        (8, "ambiguous"),
        (1, "ambiguous"),
        (-1, "unavailable"),
        (True, "unavailable"),
        ("bad", "unavailable"),
        ("NaN", "unavailable"),
        (0, "below_limit"),
        ("0.5", "below_limit"),
        (None, "below_limit"),
    ],
)
def test_below_limit_cannot_hide_a_contradictory_exact_channel_cell(
    value: object, status: str
) -> None:
    convention = ReportingConvention(
        "synthetic same-channel same-unit limit", "laboratory", reported_limit="1"
    )
    assert (
        reporting_state(
            present=True, value=value, convention=convention, reported_below_limit=True
        )["status"]
        == status
    )
    assert (
        reporting_state(
            present=False, value=None, convention=convention, reported_below_limit=True
        )["status"]
        == "below_limit"
    )


@pytest.mark.parametrize("value", [0, "0.5", None])
def test_valid_below_limit_retains_the_supplied_numeric_value(value: object) -> None:
    convention = ReportingConvention(
        "same-channel source limit", "laboratory", reported_limit="1"
    )
    row = reporting_state(
        present=True, value=value, convention=convention, reported_below_limit=True
    )
    assert row["status"] == "below_limit"
    assert row["reported_value"] == (str(value) if value is not None else None)


@pytest.mark.parametrize("value", [0, 4, "malformed"])
def test_absent_cell_cannot_discard_a_supplied_value(value: object) -> None:
    """A contradictory presence flag must not turn a supplied count into zero."""
    convention = ReportingConvention(
        "protocol",
        "group",
        complete_target_list=True,
        implicit_zeros=True,
        independent_trials=100,
    )
    result = reporting_state(present=False, value=value, convention=convention)
    assert result["status"] == "ambiguous"
    assert result["reason"] == "value_conflicts_with_absent_cell"


def test_single_pass_endpoint_states_preserve_positive_and_unknown() -> None:
    from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.reporting import (
        endpoint_state,
    )

    assert (
        endpoint_state(iter(("recorded_zero", "recorded_positive")))
        == "reported_detection"
    )
    assert (
        endpoint_state(iter(("recorded_zero", "unreported"))) == "unresolved_reporting"
    )
    assert endpoint_state(iter(())) == "unavailable_no_dated_samples"
