"""Keep proportions, model alternatives and unavailable panels distinct."""

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.comparisons import (
    Endpoint,
    IndicatorProfile,
    compare_alternatives,
    profile_direction,
)


def profile(model: str, older: Endpoint, younger: Endpoint) -> IndicatorProfile:
    return IndicatorProfile(
        "dataset",
        "site",
        model,
        "source_cereal_lookup",
        "reported_native_panel_nisp",
        older,
        younger,
    )


def test_whole_model_signs_use_exact_declared_panel_and_are_order_invariant() -> None:
    first = profile("a", Endpoint(("old-a",), 50, 100), Endpoint(("young-a",), 1, 100))
    second = profile(
        "b", Endpoint(("old-b",), 34, 100), Endpoint(("young-b",), 50, 100)
    )
    result = compare_alternatives(first, second)
    assert result == compare_alternatives(second, first)
    assert result["status"] == "sign_reversal"
    assert result["probabilities"] is None
    row = profile_direction(first)
    assert row["difference"] == "-49/100"
    assert (row["older_numerator"], row["older_denominator"]) == (50, 100)
    assert (row["younger_numerator"], row["younger_denominator"]) == (1, 100)
    assert row["denominator_definition"] == "reported_native_panel_nisp"


def test_missing_window_and_zero_denominator_do_not_become_zero_trends() -> None:
    first = profile("a", Endpoint(("old",), 1, 10), Endpoint(("young",), 0, 10))
    observed_zero = profile_direction(first)
    assert (
        observed_zero["younger_numerator"],
        observed_zero["younger_denominator"],
    ) == (0, 10)
    assert observed_zero["difference"] == "-1/10"
    for missing in (
        Endpoint((), None, None),
        Endpoint(("young",), 0, 0),
        Endpoint(("young",), None, 10),
    ):
        other = profile("b", Endpoint(("old",), 1, 10), missing)
        row = profile_direction(other)
        assert row["direction"] is None
        assert row["younger_numerator"] == missing.numerator
        assert row["younger_denominator"] == missing.denominator
        assert (
            compare_alternatives(first, other)["status"]
            == "comparison_lost_under_alternative"
        )


def test_foreign_panels_and_invalid_counts_are_refused() -> None:
    with pytest.raises(ValueError):
        Endpoint(("x",), 2, 1).proportion()
    with pytest.raises(ValueError):
        Endpoint(("x",), True, 1).proportion()
    with pytest.raises(ValueError):
        Endpoint((), 0, 0).proportion()
    with pytest.raises(ValueError):
        profile_direction(
            profile("a", Endpoint(("same",), 1, 2), Endpoint(("same",), 1, 2))
        )
    with pytest.raises(ValueError):
        compare_alternatives(
            profile("a", Endpoint(("o",), 1, 2), Endpoint(("y",), 1, 2)),
            profile("a", Endpoint(("o",), 1, 2), Endpoint(("y",), 1, 2)),
        )


def test_two_unavailable_alternatives_are_not_called_a_loss() -> None:
    first = profile("a", Endpoint((), None, None), Endpoint(("y",), 1, 2))
    second = profile("b", Endpoint((), None, None), Endpoint(("y",), 1, 2))
    assert (
        compare_alternatives(first, second)["status"]
        == "comparison_unavailable_under_both"
    )


@pytest.mark.parametrize("identity", [" ", " model", "model "])
def test_ambiguous_model_and_sample_identity_are_not_promoted(identity: str) -> None:
    with pytest.raises(ValueError, match="identities"):
        Endpoint((identity,), 1, 2).proportion()
    with pytest.raises(ValueError, match="identities"):
        profile_direction(
            profile(identity, Endpoint(("old",), 1, 2), Endpoint(("young",), 1, 2))
        )


def test_unhashable_sample_identity_is_refused_before_deduplication() -> None:
    with pytest.raises(ValueError, match="identities"):
        Endpoint((["invalid"],), 1, 2).proportion()  # type: ignore[arg-type]
