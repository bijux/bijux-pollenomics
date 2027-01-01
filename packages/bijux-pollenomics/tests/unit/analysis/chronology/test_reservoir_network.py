"""Controls for graph identifiability and paired covariance."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.reservoir_network import Pair, contrast


def test_connected_contrast_preserves_covariance() -> None:
    pairs = (Pair("land", "shell", F(10), True), Pair("shell", "fish", F(3), True))
    covariance = ((F(4), F(1)), (F(1), F(9)))
    assert contrast(("land", "shell", "fish"), pairs, "land", "fish", covariance) == (
        F(13),
        F(15),
    )
    assert contrast(("land", "shell", "fish"), pairs, "fish", "land", covariance) == (
        F(-13),
        F(15),
    )


def test_disconnected_or_uncertain_pairs_are_not_claimed() -> None:
    with pytest.raises(ValueError, match="disconnected"):
        contrast(("a", "b"), (), "a", "b", ())
    with pytest.raises(ValueError, match="contemporaneity"):
        contrast(("a", "b"), (Pair("a", "b", F(1), False),), "a", "b", ((F(1),),))


def test_redundant_inconsistent_cycle_is_rejected() -> None:
    pairs = (
        Pair("a", "b", F(1), True),
        Pair("b", "c", F(1), True),
        Pair("a", "c", F(3), True),
    )
    with pytest.raises(ValueError, match="cycle"):
        contrast(
            ("a", "b", "c"),
            pairs,
            "a",
            "c",
            ((F(1), F(0), F(0)), (F(0), F(1), F(0)), (F(0), F(0), F(1))),
        )


def test_invalid_covariance_rejected_even_if_requested_variance_positive() -> None:
    pairs = (Pair("a", "b", F(1), True), Pair("b", "c", F(1), True))
    with pytest.raises(ValueError, match="positive semidefinite"):
        contrast(("a", "b", "c"), pairs, "a", "b", ((F(1), F(2)), (F(2), F(1))))


def test_common_anchor_connects_components_with_a_qualified_comparison() -> None:
    pairs = (Pair("a", "anchor", F(2), True), Pair("anchor", "b", F(4), True))
    assert contrast(
        ("a", "b", "anchor"), pairs, "a", "b", ((F(1), F(0)), (F(0), F(1)))
    ) == (F(6), F(2))
